use std::collections::{BTreeMap, BTreeSet};
use std::fs;
use std::path::Path;

use regex::Regex;
use serde_json::Value;

use crate::design::{self, BUILD_IT_FIRST, NOT_APPROVED, SAMPLE_FEATURE};
use crate::project::{Outcome, files_under, read, root, tracked_files};

const FEATURE_REQUIRED: &[&str] = &[
    "Cargo.toml",
    "src/lib.rs",
    "src/routes.rs",
    "src/schemas.rs",
    "src/service.rs",
];
const CRATES_ALLOWED: &[&str] = &["api", "features", "rules", "shared"];
const FRONTEND_SRC_ALLOWED: &[&str] = &[
    "main.tsx",
    "app.tsx",
    "router.ts",
    "routeTree.gen.ts",
    "routes",
    "index.css",
    "vite-env.d.ts",
    "features",
    "components",
    "lib",
    "test",
];
const INSTRUCTION_LIMITS: &[(&str, usize)] = &[("AGENTS.md", 6), ("CLAUDE.md", 2)];
const FORBIDDEN_INSTRUCTION_PATHS: &[&str] = &[
    ".claude/rules",
    ".cursor/rules",
    ".cursorrules",
    ".github/copilot-instructions.md",
];
const SKILL_LINE_LIMIT: usize = 80;
const CONFLICT_PREFIXES: &[&str] = &["<<<<<<< ", ">>>>>>> "];
const TEXT_SUFFIXES: &[&str] = &[
    "rs", "sql", "lean", "ts", "tsx", "js", "mjs", "cjs", "json", "toml", "yml", "yaml", "md",
    "mk", "sh", "css", "html", "ini", "cfg", "txt", "",
];
const LARGEST_TEXT: u64 = 2_000_000;
const INSTRUCTION_ADVICE: &str = "Rules for agents live in checks, not prose. Turn the rule into a lint rule, a type, a test, \
    or the failure message of a script under scripts/, then delete the text.";

type Names = BTreeSet<String>;

fn entries(folder: &str) -> Names {
    let listed = fs::read_dir(root().join(folder))
        .into_iter()
        .flatten()
        .flatten();
    listed
        .map(|entry| entry.file_name().to_string_lossy().into_owned())
        .filter(|name| name != ".DS_Store")
        .collect()
}

fn feature_names(folder: &str) -> Names {
    let holds_files = |name: &String| !files_under(&root().join(folder).join(name)).is_empty();
    entries(folder).into_iter().filter(holds_files).collect()
}

fn exists(path: &str) -> bool {
    root().join(path).exists()
}

fn layout_findings() -> Vec<String> {
    let mut findings = Vec::new();
    for name in entries("backend/crates") {
        if !CRATES_ALLOWED.contains(&name.as_str()) {
            findings.push(format!(
                "backend/crates/{name} is outside the layout. \
                Put feature code in backend/crates/features/<name>/ and shared code in backend/crates/shared/."
            ));
        }
    }
    for name in entries("frontend/src") {
        if !FRONTEND_SRC_ALLOWED.contains(&name.as_str()) {
            findings.push(format!(
                "frontend/src/{name} is outside the layout. \
                Put feature code in frontend/src/features/<name>/, shared helpers in frontend/src/lib/ \
                and shared components in frontend/src/components/."
            ));
        }
    }
    findings
}

fn backend_findings(features: &Names) -> Vec<String> {
    let registry = read("backend/crates/api/src/registry.rs");
    let mut findings = Vec::new();
    for name in features {
        let folder = format!("backend/crates/features/{name}");
        for required in FEATURE_REQUIRED {
            if !exists(&format!("{folder}/{required}")) {
                findings.push(format!("{folder}/{required} is missing."));
            }
        }
        if files_under(&root().join(&folder).join("src/tests")).is_empty() {
            findings.push(format!("{folder}/src/tests/ needs at least one test file."));
        }
        if !registry.contains(&format!("{name}::router()")) {
            findings.push(format!(
                "Feature '{name}' is not served. Add `.merge({name}::router())` in backend/crates/api/src/registry.rs."
            ));
        }
    }
    findings
}

fn frontend_findings(features: &Names) -> Vec<String> {
    let mut findings = Vec::new();
    for name in features {
        let folder = format!("frontend/src/features/{name}");
        if !exists(&format!("{folder}/index.ts")) {
            findings.push(format!("{folder}/index.ts is missing."));
        }
        let is_test = |path: &Path| {
            let text = path.to_string_lossy();
            text.ends_with(".test.ts") || text.ends_with(".test.tsx")
        };
        if !files_under(&root().join(&folder))
            .iter()
            .any(|path| is_test(path))
        {
            findings.push(format!("{folder}/ needs at least one *.test.tsx file."));
        }
        let browser_test = format!("frontend/e2e/{name}.spec.ts");
        if !exists(&browser_test) {
            findings.push(format!(
                "{browser_test} is missing: every frontend feature has a browser test."
            ));
        } else if !read(&browser_test).contains("expectCleanDesign(page)") {
            findings.push(format!(
                "{browser_test} never scans the rendered design. \
                Call `await expectCleanDesign(page)` from '../design-scan.ts' with data, when empty and on an error."
            ));
        }
    }
    findings
}

fn one_sided_findings(backend: &Names, frontend: &Names) -> Vec<String> {
    let settings: Value = serde_json::from_str(&read("app.json")).unwrap_or_default();
    let accepted = |side: &str| -> Names {
        let listed = settings["structure"][side].as_array().into_iter().flatten();
        listed
            .filter_map(Value::as_str)
            .map(ToOwned::to_owned)
            .collect()
    };
    let sides = [
        (
            backend,
            frontend,
            "backend_only",
            "the backend",
            "frontend/src/features/",
        ),
        (
            frontend,
            backend,
            "frontend_only",
            "the frontend",
            "backend/crates/features/",
        ),
    ];
    let mut findings = Vec::new();
    for (here, there, setting, side, missing) in sides {
        let accepted = accepted(setting);
        for name in here
            .difference(there)
            .filter(|name| !accepted.contains(*name))
        {
            findings.push(format!(
                "Feature '{name}' exists in {side} but not in {missing}. \
                Create it with `make feature name={name}`, or list it under structure.{setting} in app.json."
            ));
        }
    }
    findings
}

fn design_findings(backend: &Names, frontend: &Names) -> Vec<String> {
    match design::state() {
        Err(problem) => vec![problem],
        Ok(Some(value)) if value == NOT_APPROVED => backend
            .union(frontend)
            .filter(|name| name.as_str() != SAMPLE_FEATURE)
            .map(|name| {
                format!(
                    "Feature '{name}' was added before the design system was approved \
                    (app.json has \"design\": \"none\"). {BUILD_IT_FIRST}"
                )
            })
            .collect(),
        Ok(_) => Vec::new(),
    }
}

fn instruction_findings(tracked: &[String]) -> Vec<String> {
    let mut findings = Vec::new();
    for (name, limit) in INSTRUCTION_LIMITS {
        if read(name).lines().count() > *limit {
            findings.push(format!(
                "{name} has grown past {limit} lines. {INSTRUCTION_ADVICE}"
            ));
        }
        let nested = tracked
            .iter()
            .filter(|path| path.ends_with(&format!("/{name}")));
        findings.extend(nested.map(|path| format!("{path} exists. {INSTRUCTION_ADVICE}")));
    }
    let forbidden = FORBIDDEN_INSTRUCTION_PATHS
        .iter()
        .filter(|path| exists(path));
    findings.extend(forbidden.map(|path| format!("{path} exists. {INSTRUCTION_ADVICE}")));
    findings
}

fn make_targets() -> Result<Names, regex::Error> {
    let target = Regex::new(r"(?m)^([a-z][\w-]*):")?;
    let text = read("Makefile") + "\n" + &read("verify.mk");
    Ok(target
        .captures_iter(&text)
        .map(|found| found[1].to_owned())
        .collect())
}

fn skill_findings(tracked: &[String]) -> Result<Vec<String>, regex::Error> {
    let header = Regex::new(r"(?s)\A---\n(.*?)\n---\n")?;
    let field = Regex::new(r"(?m)^(\w[\w-]*):[ \t]*(.*)$")?;
    let mention = Regex::new(r"`make ([a-z][\w-]*)")?;
    let targets = make_targets()?;
    let mut findings = Vec::new();
    for path in tracked
        .iter()
        .filter(|path| path.starts_with(".claude/skills/") && path.ends_with("/SKILL.md"))
    {
        let text = read(path);
        let front = header
            .captures(&text)
            .map(|found| found[1].to_owned())
            .unwrap_or_default();
        let fields: BTreeMap<String, String> = field
            .captures_iter(&front)
            .map(|found| (found[1].to_owned(), found[2].to_owned()))
            .collect();
        let folder = path.rsplit('/').nth(1).unwrap_or_default();
        if fields.get("name").map(String::as_str) != Some(folder) {
            findings.push(format!(
                "{path}: `name` in the header must be '{folder}', the folder it is in."
            ));
        }
        if fields.get("description").is_none_or(String::is_empty) {
            findings.push(format!(
                "{path}: the header needs a `description` that says when to use the skill."
            ));
        }
        if text.lines().count() > SKILL_LINE_LIMIT {
            findings.push(format!(
                "{path} has grown past {SKILL_LINE_LIMIT} lines. Skills hold steps, not rules: move its rules into checks. \
                Install a skill somebody else wrote in ~/.claude/skills instead."
            ));
        }
        let mentioned: Names = mention
            .captures_iter(&text)
            .map(|found| found[1].to_owned())
            .collect();
        findings.extend(mentioned.difference(&targets).map(|target| {
            format!("{path} mentions `make {target}`, which does not exist. Run `make help` for the commands.")
        }));
    }
    Ok(findings)
}

pub fn conflict_findings(tracked: &[String]) -> Vec<String> {
    let mut findings = Vec::new();
    for path in tracked {
        let suffix = Path::new(path)
            .extension()
            .unwrap_or_default()
            .to_string_lossy()
            .into_owned();
        let size = root()
            .join(path)
            .metadata()
            .map_or(0, |metadata| metadata.len());
        if !TEXT_SUFFIXES.contains(&suffix.as_str()) || size > LARGEST_TEXT {
            continue;
        }
        let text = fs::read_to_string(root().join(path)).unwrap_or_default();
        let marked = text.lines().position(|line| {
            CONFLICT_PREFIXES
                .iter()
                .any(|prefix| line.starts_with(prefix))
        });
        if let Some(position) = marked {
            findings.push(format!(
                "{path}:{}: merge conflict marker. \
                Resolve the conflict, keeping both the template change and the project change.",
                position + 1
            ));
        }
    }
    findings
}

pub fn check() -> Outcome {
    let tracked = tracked_files();
    let (backend, frontend) = (
        feature_names("backend/crates/features"),
        feature_names("frontend/src/features"),
    );
    let findings = [
        layout_findings(),
        backend_findings(&backend),
        frontend_findings(&frontend),
        one_sided_findings(&backend, &frontend),
        design_findings(&backend, &frontend),
        instruction_findings(&tracked),
        skill_findings(&tracked)?,
        conflict_findings(&tracked),
    ]
    .concat();
    for finding in &findings {
        println!("{finding}");
    }
    Ok(u8::from(!findings.is_empty()))
}
