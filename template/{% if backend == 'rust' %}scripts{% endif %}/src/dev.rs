use std::path::PathBuf;
use std::process::{Child, Command};
use std::thread::sleep;
use std::time::{Duration, SystemTime};

use crate::e2e::build_api;
use crate::project::{Outcome, backend, files_under, root, setting};

const LOOK_EVERY: Duration = Duration::from_millis(500);
const DEFAULT_PORT: &str = "8000";

fn newest_change() -> Option<SystemTime> {
    let folders = ["crates", "migrations", ".sqlx"].map(|name| backend().join(name));
    let mut files: Vec<PathBuf> = folders
        .iter()
        .flat_map(|folder| files_under(folder))
        .collect();
    files.push(backend().join("Cargo.toml"));
    files
        .iter()
        .filter_map(|path| path.metadata().ok()?.modified().ok())
        .max()
}

fn start(api: &str) -> std::io::Result<Child> {
    Command::new(api)
        .env(
            "API_PORT",
            setting("API_PORT").unwrap_or_else(|| DEFAULT_PORT.to_owned()),
        )
        .env("LOG_FILE", root().join(".logs/dev.jsonl"))
        .spawn()
}

fn stop(running: Option<Child>) {
    if let Some(mut child) = running {
        let _ = child.kill();
        let _ = child.wait();
    }
}

pub fn serve() -> Outcome {
    let mut running = None;
    let mut built = None;
    loop {
        let changed = newest_change();
        if changed != built {
            built = changed;
            match build_api() {
                Ok(api) => {
                    stop(running.take());
                    running = Some(start(&api)?);
                }
                Err(problem) => println!("{problem} The last version that did is still running."),
            }
        }
        sleep(LOOK_EVERY);
    }
}
