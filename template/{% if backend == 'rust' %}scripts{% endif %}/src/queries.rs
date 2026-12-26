use std::fs;

use crate::db::Throwaway;
use crate::project::{Outcome, backend, backend_copy, command, exit_code};

const COPIED: &[&str] = &["Cargo.toml", "Cargo.lock", "crates", "migrations", ".sqlx"];

pub fn run(words: &[&str]) -> Outcome {
    let only_check = words.contains(&"--check");
    let database = Throwaway::migrated("queries")?;
    fs::create_dir_all(backend().join(".sqlx"))?;
    let copy = backend_copy("queries", COPIED)?;
    let mut prepare = command(&["cargo", "sqlx", "prepare", "--workspace"], &copy);
    if only_check {
        prepare.arg("--check");
    }
    prepare.args(["--", "--all-targets", "--quiet"]);
    let status = prepare
        .env("DATABASE_URL", &database.url)
        .env("SQLX_OFFLINE", "false")
        .env("CARGO_TARGET_DIR", backend().join("target/queries-build"))
        .status()?;
    if status.success() && !only_check {
        fs::remove_dir_all(backend().join(".sqlx"))?;
        fs::rename(copy.join(".sqlx"), backend().join(".sqlx"))?;
    }
    Ok(exit_code(status))
}
