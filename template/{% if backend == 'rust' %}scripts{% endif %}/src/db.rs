use std::error::Error;
use std::process::{Command, Output, id};

use crate::project::{Outcome, all_output, backend, command, root, setting};

const NO_DATABASE: &str = "Missing: DATABASE_URL. Run `make setup`, which writes .env, or set it.";

pub fn url() -> Result<String, String> {
    setting("DATABASE_URL").ok_or_else(|| NO_DATABASE.to_owned())
}

fn split(url: &str) -> (&str, &str, &str) {
    let (address, options) = url.split_once('?').unwrap_or((url, ""));
    let start = address.find("://").map_or(0, |at| at + 3);
    match address[start..].find('/') {
        Some(at) => (&address[..start + at], &address[start + at + 1..], options),
        None => (address, "", options),
    }
}

pub fn with_database(url: &str, name: &str) -> String {
    let (server, _, options) = split(url);
    let separator = if options.is_empty() { "" } else { "?" };
    format!("{server}/{name}{separator}{options}")
}

fn without_password(url: &str) -> String {
    let Some((before, after)) = url.rsplit_once('@') else {
        return url.to_owned();
    };
    let start = before.find("://").map_or(0, |at| at + 3);
    match before[start..].split_once(':') {
        Some((user, _)) => format!("{}{user}:***@{after}", &before[..start]),
        None => url.to_owned(),
    }
}

fn sqlx(words: &[&str], url: &str) -> std::io::Result<Output> {
    Command::new("sqlx")
        .args(words)
        .env("DATABASE_URL", url)
        .current_dir(backend())
        .output()
}

fn must(words: &[&str], url: &str) -> Result<(), Box<dyn Error>> {
    let done = sqlx(words, url)
        .map_err(|problem| format!("Could not run sqlx ({problem}). Run `make setup`."))?;
    if done.status.success() {
        Ok(())
    } else {
        Err(format!("sqlx {} failed:\n{}", words.join(" "), all_output(&done)).into())
    }
}

pub fn migrate(url: &str) -> Result<(), Box<dyn Error>> {
    must(&["migrate", "run"], url)
}

pub fn ensure() -> Outcome {
    let url = url()?;
    if must(&["database", "create"], &url).is_err() {
        println!("Postgres is not answering at DATABASE_URL; starting it with Docker Compose.");
        let started = command(&["docker", "compose", "up", "-d", "--wait", "db"], &root()).status();
        if !started.is_ok_and(|status| status.success()) {
            println!(
                "Could not start Postgres. Start Docker, or point DATABASE_URL at a running server. \
                If another program took the port, delete .env and run `make setup`."
            );
            return Ok(1);
        }
        must(&["database", "create"], &url)?;
    }
    println!("Postgres is ready at {}", without_password(&url));
    Ok(0)
}

pub fn answers() -> bool {
    url().is_ok_and(|url| sqlx(&["migrate", "info"], &url).is_ok_and(|done| done.status.success()))
}

pub fn manage(words: &[&str]) -> Outcome {
    match words {
        ["ensure"] => ensure(),
        ["migrate"] => {
            migrate(&url()?)?;
            println!("Every migration is applied.");
            Ok(0)
        }
        _ => Err("Use: db ensure, or db migrate".into()),
    }
}

pub struct Throwaway {
    pub url: String,
}

impl Throwaway {
    pub fn migrated(purpose: &str) -> Result<Self, Box<dyn Error>> {
        let main = url()?;
        let base = Some(split(&main).1)
            .filter(|name| !name.is_empty())
            .unwrap_or("app");
        let own = format!("{base}_{purpose}_{}", id());
        let database = Self {
            url: with_database(&main, &own),
        };
        must(&["database", "create"], &database.url)?;
        migrate(&database.url)?;
        Ok(database)
    }
}

impl Drop for Throwaway {
    fn drop(&mut self) {
        if let Err(problem) = must(&["database", "drop", "-y", "--force"], &self.url) {
            println!("A temporary database was left behind. {problem}");
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{with_database, without_password};

    #[test]
    fn the_database_name_is_replaced_and_the_options_are_kept() {
        assert_eq!(
            with_database("postgres://u:p@h:1/app?sslmode=off", "x"),
            "postgres://u:p@h:1/x?sslmode=off"
        );
        assert_eq!(with_database("postgres://h", "x"), "postgres://h/x");
    }

    #[test]
    fn a_password_is_never_shown() {
        assert_eq!(
            without_password("postgres://u:p@h:1/app"),
            "postgres://u:***@h:1/app"
        );
        assert_eq!(without_password("postgres://u@h/app"), "postgres://u@h/app");
    }
}
