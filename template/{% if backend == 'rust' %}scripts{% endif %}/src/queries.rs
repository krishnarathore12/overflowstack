use crate::db::Throwaway;
use crate::project::{Outcome, backend, command, exit_code};

pub fn run(words: &[&str]) -> Outcome {
    let database = Throwaway::migrated("queries")?;
    let mut prepare = command(&["cargo", "sqlx", "prepare", "--workspace"], &backend());
    if words.contains(&"--check") {
        prepare.arg("--check");
    }
    prepare.args(["--", "--all-targets", "--quiet"]);
    let status = prepare
        .env("DATABASE_URL", &database.url)
        .env("SQLX_OFFLINE", "false")
        .status()?;
    Ok(exit_code(status))
}
