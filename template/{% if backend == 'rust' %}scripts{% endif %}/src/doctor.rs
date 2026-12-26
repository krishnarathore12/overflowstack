use std::env;
use std::fs;
use std::os::unix::fs::PermissionsExt;

use serde_json::Value;

use crate::db;
use crate::project::{Outcome, backend, git_text, read, root, setting, succeeds, tracked_files};
use crate::proofs;
use crate::structure::conflict_findings;

const REQUIRED_TOOLS: &[&str] = &[
    "git",
    "make",
    "cargo",
    "uv",
    "node",
    "pnpm",
    "jq",
    "gitleaks",
    "sqlx",
    "cargo-nextest",
    "cargo-shear",
    "cargo-deny",
];
const HOOK_SCRIPTS: &[&str] = &[
    ".claude/hooks/post-edit.sh",
    ".claude/hooks/stop-gate.sh",
    ".claude/hooks/session-start.sh",
    ".githooks/pre-commit",
    ".githooks/pre-push",
];

enum Finding {
    Fine(String),
    Skipped(String),
    Problem(String),
}

use Finding::{Fine, Problem, Skipped};

fn expect(condition: bool, fine: &str, problem: &str) -> Finding {
    if condition {
        Fine(fine.to_owned())
    } else {
        Problem(problem.to_owned())
    }
}

fn is_installed(tool: &str) -> bool {
    env::split_paths(&env::var_os("PATH").unwrap_or_default())
        .any(|folder| folder.join(tool).is_file())
}

fn tools() -> Finding {
    let for_proofs: &[&str] = if proofs::are_used() {
        &["cargo-hax"]
    } else {
        &[]
    };
    let missing: Vec<&str> = REQUIRED_TOOLS
        .iter()
        .chain(for_proofs)
        .copied()
        .filter(|tool| !is_installed(tool))
        .collect();
    expect(
        missing.is_empty(),
        "required tools are installed",
        &format!(
            "missing tools: {}. Run `make setup`, which installs the Rust ones.",
            missing.join(", ")
        ),
    )
}

fn repository() -> Finding {
    if git_text(&["rev-parse", "--is-inside-work-tree"]).is_empty() {
        return Problem("not a git repository. Run `make setup`.".to_owned());
    }
    expect(
        !git_text(&["rev-parse", "--verify", "-q", "HEAD"]).is_empty(),
        "git repository with at least one commit",
        "no commits yet. Run `make setup`.",
    )
}

fn git_hooks() -> Finding {
    expect(
        git_text(&["config", "--get", "core.hooksPath"]).trim() == ".githooks",
        "git hooks run verify-fast on commit and verify on push",
        "git hooks are not installed. Run `git config core.hooksPath .githooks` (or `make setup`).",
    )
}

fn hook_scripts() -> Finding {
    let runs = |name: &&str| {
        fs::metadata(root().join(name))
            .is_ok_and(|metadata| metadata.permissions().mode() & 0o111 != 0)
    };
    let broken: Vec<&str> = HOOK_SCRIPTS
        .iter()
        .copied()
        .filter(|name| !runs(name))
        .collect();
    expect(
        broken.is_empty(),
        "hook scripts are present and executable",
        &format!(
            "hook scripts missing or not executable: {}. Run `chmod +x` on them.",
            broken.join(", ")
        ),
    )
}

fn claude_settings() -> Finding {
    let settings: Value = serde_json::from_str(&read(".claude/settings.json")).unwrap_or_default();
    let absent: Vec<&str> = ["PostToolUse", "Stop", "SessionStart"]
        .into_iter()
        .filter(|event| settings["hooks"][event].is_null())
        .collect();
    expect(
        absent.is_empty(),
        "Claude Code hooks are registered",
        &format!(".claude/settings.json has no {} hook.", absent.join(", ")),
    )
}

fn dependencies() -> Finding {
    if !root().join("frontend/node_modules").is_dir() {
        return Problem(
            "dependencies not installed (frontend/node_modules). Run `make setup`.".to_owned(),
        );
    }
    expect(
        succeeds(
            &[
                "cargo",
                "metadata",
                "--locked",
                "--offline",
                "--format-version=1",
            ],
            &backend(),
        ),
        "dependencies are installed and the backend lockfile matches",
        "backend/Cargo.lock does not match Cargo.toml, or packages are not downloaded. Run `make relock`.",
    )
}

fn environment() -> Finding {
    expect(
        setting("DATABASE_URL").is_some(),
        "this folder has its own database address and ports",
        "no .env, so this folder has no database or ports of its own. Run `make setup`.",
    )
}

fn database() -> Finding {
    expect(
        db::answers(),
        "Postgres answers at DATABASE_URL",
        "Postgres is not answering at DATABASE_URL. Run `make db-up` (needs Docker running).",
    )
}

fn conflict_markers() -> Finding {
    expect(
        conflict_findings(&tracked_files()).is_empty(),
        "no merge conflict markers",
        "merge conflict markers found. Run `make check name=structure` for the list.",
    )
}

fn merge_rule() -> Finding {
    if !git_text(&["remote", "get-url", "origin"]).contains("github.com") {
        return Skipped("no GitHub remote yet, so no merge rule to check".to_owned());
    }
    if !is_installed("gh") {
        return Skipped(
            "the gh CLI is not installed, so the merge rule was not checked".to_owned(),
        );
    }
    let words = [
        "gh",
        "api",
        "repos/{owner}/{repo}/rulesets",
        "--jq",
        ".[].name",
    ];
    let Some(listed) = crate::project::command(&words, &root())
        .output()
        .ok()
        .filter(|output| output.status.success())
    else {
        return Problem(
            "could not read the repository rulesets. Your GitHub plan may not offer them for this repository.".to_owned(),
        );
    };
    expect(
        String::from_utf8_lossy(&listed.stdout)
            .lines()
            .any(|name| name == "overflowstack-main"),
        "GitHub requires a pull request and a passing verify job on main",
        "the merge rule is missing, so nothing requires `verify` to pass. Run `bash scripts/github_ruleset.sh`.",
    )
}

pub fn check() -> Outcome {
    let findings = [
        tools(),
        repository(),
        git_hooks(),
        hook_scripts(),
        claude_settings(),
        dependencies(),
        environment(),
        database(),
        conflict_markers(),
        merge_rule(),
    ];
    let mut problems = 0;
    for finding in &findings {
        match finding {
            Fine(message) => println!("ok    {message}"),
            Skipped(message) => println!("skip  {message}"),
            Problem(message) => {
                problems += 1;
                println!("FAIL  {message}");
            }
        }
    }
    if problems > 0 {
        println!("\n{problems} problem(s). The checks are only as strong as this setup.");
        return Ok(1);
    }
    println!("\nSetup is healthy.");
    Ok(0)
}
