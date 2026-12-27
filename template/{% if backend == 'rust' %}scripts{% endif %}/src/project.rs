use std::collections::BTreeMap;
use std::env;
use std::error::Error;
use std::ffi::OsStr;
use std::fs;
use std::io;
use std::path::{Path, PathBuf};
use std::process::{Command, Output};

pub type Outcome = Result<u8, Box<dyn Error>>;

pub fn home() -> PathBuf {
    let scripts =
        env::var_os("CARGO_MANIFEST_DIR").map_or_else(|| PathBuf::from("scripts"), PathBuf::from);
    scripts
        .parent()
        .map_or_else(|| PathBuf::from("."), Path::to_path_buf)
}

pub fn root() -> PathBuf {
    env::var_os("RATCHET_ROOT")
        .filter(|folder| !folder.is_empty())
        .map_or_else(home, PathBuf::from)
}

pub fn backend() -> PathBuf {
    root().join("backend")
}

pub fn frontend() -> PathBuf {
    root().join("frontend")
}

pub fn command<S: AsRef<OsStr>>(words: &[S], folder: &Path) -> Command {
    let mut command = Command::new(&words[0]);
    command.args(&words[1..]).current_dir(folder);
    command
}

fn copy_tree(from: &Path, to: &Path) -> Result<(), Box<dyn Error>> {
    if from.is_file() {
        fs::create_dir_all(to.parent().unwrap_or(to))?;
        fs::copy(from, to)?;
        return Ok(());
    }
    for entry in fs::read_dir(from)?.flatten() {
        if entry.file_name() != ".lake" && entry.file_name() != "target" {
            copy_tree(&entry.path(), &to.join(entry.file_name()))?;
        }
    }
    Ok(())
}

pub fn backend_copy(name: &str, parts: &[&str]) -> Result<PathBuf, Box<dyn Error>> {
    let copy = backend().join("target").join(name);
    let _ = fs::remove_dir_all(&copy);
    for part in parts {
        copy_tree(&backend().join(part), &copy.join(part))?;
    }
    Ok(copy)
}

pub fn exit_code(status: std::process::ExitStatus) -> u8 {
    status
        .code()
        .and_then(|code| u8::try_from(code).ok())
        .unwrap_or(1)
}

pub fn all_output(output: &Output) -> String {
    format!(
        "{}{}",
        String::from_utf8_lossy(&output.stdout),
        String::from_utf8_lossy(&output.stderr)
    )
}

pub fn succeeds(words: &[&str], folder: &Path) -> bool {
    command(words, folder)
        .output()
        .is_ok_and(|output| output.status.success())
}

pub fn git(arguments: &[&str]) -> io::Result<Output> {
    Command::new("git")
        .args(arguments)
        .current_dir(root())
        .output()
}

pub fn git_text(arguments: &[&str]) -> String {
    git(arguments)
        .ok()
        .filter(|output| output.status.success())
        .map(|output| String::from_utf8_lossy(&output.stdout).into_owned())
        .unwrap_or_default()
}

pub fn listed_files(arguments: &[&str]) -> Option<Vec<String>> {
    let output = git(arguments)
        .ok()
        .filter(|output| output.status.success())?;
    let text = String::from_utf8_lossy(&output.stdout).into_owned();
    Some(
        text.split('\0')
            .filter(|name| !name.is_empty())
            .map(ToOwned::to_owned)
            .collect(),
    )
}

pub fn tracked_files() -> Vec<String> {
    let listed = listed_files(&[
        "ls-files",
        "--cached",
        "--others",
        "--exclude-standard",
        "-z",
    ]);
    listed
        .unwrap_or_default()
        .into_iter()
        .filter(|name| root().join(name).is_file())
        .collect()
}

pub fn read(relative: &str) -> String {
    fs::read(root().join(relative))
        .map(|bytes| String::from_utf8_lossy(&bytes).into_owned())
        .unwrap_or_default()
}

pub fn files_under(folder: &Path) -> Vec<PathBuf> {
    let mut found = Vec::new();
    for entry in fs::read_dir(folder).into_iter().flatten().flatten() {
        let path = entry.path();
        if path.is_dir() {
            found.extend(files_under(&path));
        } else if entry.file_name() != ".DS_Store" {
            found.push(path);
        }
    }
    found.sort();
    found
}

pub fn shown(path: &Path) -> String {
    path.strip_prefix(root())
        .unwrap_or(path)
        .display()
        .to_string()
}

pub fn env_file() -> BTreeMap<String, String> {
    fs::read_to_string(root().join(".env"))
        .unwrap_or_default()
        .lines()
        .filter(|line| !line.trim_start().starts_with('#'))
        .filter_map(|line| line.split_once('='))
        .map(|(name, value)| (name.trim().to_owned(), value.trim().to_owned()))
        .collect()
}

pub fn setting(name: &str) -> Option<String> {
    env::var(name)
        .ok()
        .filter(|value| !value.is_empty())
        .or_else(|| env_file().remove(name).filter(|value| !value.is_empty()))
}

pub fn free_port() -> io::Result<u16> {
    Ok(std::net::TcpListener::bind(("127.0.0.1", 0))?
        .local_addr()?
        .port())
}

pub fn option<'a>(words: &[&'a str], name: &str) -> Option<&'a str> {
    let position = words.iter().position(|word| *word == name)?;
    words.get(position + 1).copied()
}
