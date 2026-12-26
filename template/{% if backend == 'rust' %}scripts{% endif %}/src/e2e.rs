use std::fs;
use std::io::Write;

use serde_json::Value;

use crate::db::Throwaway;
use crate::logs;
use crate::project::{Outcome, backend, command, exit_code, free_port, frontend, root};

pub const API_BINARY: &str = "target/debug/api";

pub fn build_api() -> Result<String, String> {
    let words = [
        "cargo", "build", "--quiet", "--locked", "-p", "api", "--bin", "api",
    ];
    match command(&words, &backend()).status() {
        Ok(status) if status.success() => Ok(backend().join(API_BINARY).display().to_string()),
        _ => Err("The API does not compile.".to_owned()),
    }
}

fn show_backend_logs() -> Outcome {
    for folder in fs::read_dir(frontend().join("test-results"))
        .into_iter()
        .flatten()
        .flatten()
    {
        let Ok(text) = fs::read_to_string(folder.path().join("requests.json")) else {
            continue;
        };
        let failure: Value = serde_json::from_str(&text)?;
        println!(
            "\nWhat the backend logged during '{}':",
            failure["title"].as_str().unwrap_or_default()
        );
        let ids: Vec<&str> = failure["ids"]
            .as_array()
            .into_iter()
            .flatten()
            .filter_map(Value::as_str)
            .collect();
        if ids.is_empty() {
            println!("No request reached the backend.");
        } else {
            logs::command(&["--source", "e2e", "--request", &ids.join(",")])?;
        }
    }
    Ok(0)
}

pub fn run(words: &[&str]) -> Outcome {
    let log_file = root().join(".logs/e2e.jsonl");
    let _ = fs::remove_file(&log_file);
    let api = build_api()?;
    let database = Throwaway::migrated("e2e")?;
    std::io::stdout().flush()?;
    let status = command(&["pnpm", "--silent", "e2e"], &frontend())
        .args(words)
        .env("API_COMMAND", format!("'{api}'"))
        .env("LOG_FILE", &log_file)
        .env("DATABASE_URL", &database.url)
        .env("API_PORT", free_port()?.to_string())
        .env("WEB_PORT", free_port()?.to_string())
        .env("BROWSER_DEBUGGING_PORT", free_port()?.to_string())
        .status()?;
    if !status.success() {
        show_backend_logs()?;
    }
    Ok(exit_code(status))
}
