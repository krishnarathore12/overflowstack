use std::env;
use std::error::Error;
use std::fs;
use std::path::PathBuf;

use serde_json::Value;

use crate::project::{backend, frontend, root};
use crate::proofs;

const BACKEND: &[&str] = &["backend/", "scripts/", "rust-toolchain.toml", "app.json"];
const FRONTEND: &[&str] = &["frontend/", "scripts/", "app.json", "backend/openapi.json"];
const CONTRACT: &[&str] = &[
    "backend/",
    "scripts/",
    "rust-toolchain.toml",
    "frontend/src/lib/api/",
    "frontend/package.json",
    "frontend/pnpm-lock.yaml",
    "frontend/.pnpmfile.cjs",
];
const RUST_COMMENTS: &[&str] = &["backend/", "scripts/", "frontend/pnpm-lock.yaml"];
const PROOFS: &[&str] = &[
    "backend/crates/rules/",
    "backend/.cargo/",
    "backend/Cargo.toml",
    "backend/Cargo.lock",
    "backend/hax.toml",
    "rust-toolchain.toml",
    "scripts/",
];
const ALWAYS: &[&str] = &[];
const FAST: &[&str] = &["fast", "full"];
const ONLY_FAST: &[&str] = &["fast"];
const FULL: &[&str] = &["full"];
const NO_DATABASE: &str = "not test(/(^|::)db::/)";

#[derive(Clone, Debug)]
pub struct Check {
    pub name: String,
    pub modes: Vec<String>,
    pub folder: PathBuf,
    pub command: Vec<String>,
    pub environment: Vec<(String, String)>,
    pub hint: String,
    pub after: Vec<String>,
    pub inputs: Vec<String>,
    pub skips_in_full: bool,
}

impl Check {
    pub fn runs_in(&self, mode: &str) -> bool {
        self.modes.iter().any(|known| known == mode)
    }

    fn after(mut self, names: &[&str]) -> Self {
        self.after = owned(names);
        self
    }

    fn skipped_when_unchanged(mut self) -> Self {
        self.skips_in_full = true;
        self
    }

    fn with(mut self, name: &str, value: &str) -> Self {
        self.environment.push((name.to_owned(), value.to_owned()));
        self
    }
}

fn owned(words: &[&str]) -> Vec<String> {
    words.iter().map(|word| (*word).to_owned()).collect()
}

fn check(
    name: &str,
    modes: &[&str],
    folder: PathBuf,
    command: Vec<String>,
    inputs: &[&str],
    hint: &str,
) -> Check {
    Check {
        name: name.to_owned(),
        modes: owned(modes),
        folder,
        command,
        environment: Vec::new(),
        hint: hint.to_owned(),
        after: Vec::new(),
        inputs: owned(inputs),
        skips_in_full: false,
    }
}

fn own(words: &[&str]) -> Vec<String> {
    let program =
        env::current_exe().map_or_else(|_| "scripts".to_owned(), |path| path.display().to_string());
    [vec![program], owned(words)].concat()
}

fn shell(line: &str) -> Vec<String> {
    owned(&["sh", "-c", line])
}

fn cargo(line: &str) -> Vec<String> {
    line.split(' ').map(ToOwned::to_owned).collect()
}

struct PackageScripts(Value);

impl PackageScripts {
    fn read() -> Self {
        let text = fs::read_to_string(frontend().join("package.json")).unwrap_or_default();
        Self(serde_json::from_str(&text).unwrap_or_default())
    }

    fn command(&self, names: &[&str], paths: &str) -> Vec<String> {
        let mut lines = Vec::new();
        for name in names {
            match self.0["scripts"][name].as_str() {
                Some(line) => lines.push(line.to_owned()),
                None => return owned(&["pnpm", "--silent", name]),
            }
        }
        if let Some(last) = lines.last_mut() {
            *last = format!("{last} {paths}");
        }
        if lines.len() > 1 {
            lines = ["status=0".to_owned()]
                .into_iter()
                .chain(lines.iter().map(|line| format!("{line} || status=1")))
                .chain(["exit $status".to_owned()])
                .collect();
        }
        shell(&format!(
            "PATH=\"$PWD/node_modules/.bin:$PATH\"; {}",
            lines.join("; ")
        ))
    }
}

fn backend_checks() -> Vec<Check> {
    let tests = if env::var("CI").is_ok_and(|value| !value.is_empty()) {
        cargo(
            "cargo llvm-cov nextest --workspace --locked --no-fail-fast --lcov --output-path coverage.lcov",
        )
    } else {
        cargo("cargo nextest run --workspace --locked --no-fail-fast")
    };
    let fast_tests = [
        cargo("cargo nextest run --workspace --locked --no-fail-fast -E"),
        owned(&[NO_DATABASE]),
    ]
    .concat();
    vec![
        check(
            "no-comments-rust",
            FAST,
            backend(),
            cargo("../frontend/node_modules/@ast-grep/cli/ast-grep scan --config sgconfig.yml crates ../scripts/src"),
            RUST_COMMENTS,
            "Delete the comment and make the code say it instead.",
        ),
        check(
            "backend-format",
            FAST,
            backend(),
            shell("cargo fmt --check && cargo fmt --check --manifest-path ../scripts/Cargo.toml"),
            BACKEND,
            "Run `make format`.",
        ),
        check(
            "backend-lint",
            FAST,
            backend(),
            shell(
                "cargo clippy --quiet --workspace --all-targets --locked -- -D warnings && \
                cargo clippy --quiet --all-targets --locked --manifest-path ../scripts/Cargo.toml -- -D warnings",
            ),
            BACKEND,
            "Fix the code. Do not add `#[allow]`. If a query is missing from .sqlx, run `make queries`. \
            If the lock file is out of date, run `make relock`.",
        ),
        check(
            "backend-imports",
            FAST,
            root(),
            own(&["imports"]),
            BACKEND,
            "Features do not use each other, and shared does not use features. Move shared code to crates/shared.",
        ),
        check(
            "backend-tests-fast",
            ONLY_FAST,
            backend(),
            fast_tests,
            BACKEND,
            "Fix the code. Change a test only when the requirement changed. Tests that need the database go in tests/db.",
        ),
        check(
            "api-contract",
            FAST,
            root(),
            own(&["contract"]),
            CONTRACT,
            "Run `make api-types` and keep the regenerated files.",
        ),
        check(
            "database",
            FULL,
            root(),
            own(&["db", "ensure"]),
            ALWAYS,
            "Start Docker, or point DATABASE_URL at a running Postgres.",
        ),
        check(
            "backend-tests",
            FULL,
            backend(),
            tests,
            ALWAYS,
            "Fix the code. Change a test only when the requirement changed.",
        )
        .after(&["database"]),
        check(
            "backend-queries",
            FULL,
            root(),
            own(&["queries", "--check"]),
            ALWAYS,
            "A query does not match the database. Fix the query or add a migration, then run `make queries`.",
        )
        .after(&["database"]),
        check(
            "api-fuzz",
            FULL,
            root(),
            own(&["fuzz"]),
            ALWAYS,
            "Fix the route so that it does what the API description says.",
        )
        .after(&["database"]),
        check(
            "backend-unused-packages",
            FULL,
            backend(),
            shell("cargo shear && cargo shear ../scripts"),
            ALWAYS,
            "Remove the unused package from Cargo.toml.",
        ),
        check(
            "backend-dependencies",
            FULL,
            backend(),
            cargo("cargo deny --locked --log-level error check bans licenses sources"),
            ALWAYS,
            "Use another package, or stop and ask the user whether this one is allowed in backend/deny.toml.",
        ),
    ]
}

fn proof_checks() -> Vec<Check> {
    if !proofs::are_used() {
        return Vec::new();
    }
    vec![
        check(
            "lean-translation",
            FULL,
            root(),
            own(&["proofs", "translate", "--check"]),
            PROOFS,
            "Run `make proofs` and keep the files it writes.",
        )
        .skipped_when_unchanged(),
        check(
            "lean-proofs",
            FULL,
            root(),
            own(&["proofs", "check"]),
            PROOFS,
            "Fix the rule or the proof in Rules/Verification. Do not use `sorry` or an axiom, and do not change \
            Rules/acceptance. If a claim is false, stop and show the user the numbers that break it.",
        )
        .after(&["lean-translation"])
        .skipped_when_unchanged(),
    ]
}

fn frontend_checks() -> Vec<Check> {
    let scripts = PackageScripts::read();
    let frontend_check = |name: &str, modes: &[&str], line: Vec<String>, hint: &str| {
        let inputs = if modes.contains(&"fast") {
            FRONTEND
        } else {
            ALWAYS
        };
        check(name, modes, frontend(), line, inputs, hint)
    };
    vec![
        frontend_check(
            "no-comments-typescript",
            FAST,
            scripts.command(&["no-comments"], ""),
            "Delete the comment and make the code say it instead.",
        ),
        check(
            "frontend-routes",
            FAST,
            root(),
            own(&["routes"]),
            FRONTEND,
            "Run `make routes` and keep the regenerated files.",
        ),
        frontend_check(
            "frontend-format",
            FAST,
            scripts.command(&["format:check"], ""),
            "Run `make format`.",
        ),
        frontend_check(
            "frontend-lint",
            FAST,
            scripts.command(&["lint"], ""),
            "Fix the code. Do not add a disable comment.",
        ),
        frontend_check(
            "frontend-design",
            FAST,
            scripts.command(
                &["design-system", "design-rules", "design-scan"],
                "src index.html",
            ),
            "Change the design as the message says. Do not hide the finding.",
        ),
        frontend_check(
            "frontend-types",
            FAST,
            scripts.command(&["typecheck"], ""),
            "Fix the types. Do not add `@ts-expect-error`.",
        ),
        frontend_check(
            "frontend-tests",
            FAST,
            scripts.command(&["test"], ""),
            "Fix the code. Change a test only when the requirement changed.",
        ),
        frontend_check(
            "frontend-unused",
            FULL,
            scripts.command(&["knip"], ""),
            "Delete the unused file, export or package, or start using it.",
        ),
        frontend_check(
            "frontend-build",
            FULL,
            scripts.command(&["build"], ""),
            "Fix the build error.",
        )
        .after(&["frontend-types"]),
        check(
            "browser-tests",
            FULL,
            root(),
            own(&["e2e"]),
            ALWAYS,
            "Fix the user flow. The trace is in frontend/test-results.",
        )
        .after(&["database", "frontend-build"]),
    ]
}

fn builtin() -> Vec<Check> {
    let general = vec![
        check(
            "structure",
            FAST,
            root(),
            own(&["structure"]),
            ALWAYS,
            "Do what each message says: move or create the file it names, or build the design system first.",
        ),
        check(
            "no-sample-data",
            FULL,
            root(),
            own(&["sample-data"]),
            ALWAYS,
            "Finish the feature: real data in place of the made-up data. If the user has not approved the screen yet, say so.",
        ),
        check(
            "ratchet",
            FAST,
            root(),
            own(&["ratchet"]),
            ALWAYS,
            "Undo the weakening and fix the cause.",
        ),
    ];
    [general, backend_checks(), proof_checks(), frontend_checks()]
        .concat()
        .into_iter()
        .map(|check| check.with("CARGO_TERM_COLOR", "never"))
        .collect()
}

fn words(entry: &Value, field: &str) -> Option<Vec<String>> {
    let items = entry[field].as_array()?;
    Some(
        items
            .iter()
            .filter_map(Value::as_str)
            .map(ToOwned::to_owned)
            .collect(),
    )
}

pub fn all() -> Result<Vec<Check>, Box<dyn Error>> {
    let mut checks = builtin();
    let Ok(text) = fs::read_to_string(root().join("verify.project.json")) else {
        return Ok(checks);
    };
    let entries: Vec<Value> = serde_json::from_str(&text)?;
    for entry in &entries {
        let name = entry["name"]
            .as_str()
            .ok_or("verify.project.json: every check needs a name")?;
        let command = words(entry, "command")
            .filter(|command| !command.is_empty())
            .ok_or_else(|| format!("verify.project.json: {name} needs a command, as a list"))?;
        let earlier = checks.iter().map(|check| check.name.clone()).collect();
        checks.push(Check {
            name: name.to_owned(),
            modes: words(entry, "modes").unwrap_or_else(|| owned(FULL)),
            folder: root().join(entry["cwd"].as_str().unwrap_or(".")),
            command,
            environment: Vec::new(),
            hint: entry["hint"].as_str().unwrap_or_default().to_owned(),
            after: words(entry, "after").unwrap_or(earlier),
            inputs: words(entry, "inputs").unwrap_or_default(),
            skips_in_full: false,
        });
    }
    Ok(checks)
}
