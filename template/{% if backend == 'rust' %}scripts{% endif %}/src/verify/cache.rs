use std::collections::BTreeMap;
use std::env;
use std::fs::{self, File};
use std::io;
use std::path::PathBuf;
use std::time::{Duration, SystemTime, UNIX_EPOCH};

use sha2::{Digest, Sha256};

use crate::project::{git, git_text, listed_files, root};
use crate::verify::checks::Check;

pub type Digests = BTreeMap<String, String>;

pub fn state(name: &str) -> PathBuf {
    root().join(".verify").join(name)
}

fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|byte| format!("{byte:02x}")).collect()
}

pub fn fingerprint() -> String {
    if git_text(&["rev-parse", "--is-inside-work-tree"]).is_empty() {
        return String::new();
    }
    let mut digest = Sha256::new();
    let head = git_text(&["rev-parse", "--verify", "-q", "HEAD"]);
    digest.update(&head);
    if !head.is_empty()
        && let Ok(changes) = git(&["diff", "HEAD", "--binary"])
    {
        digest.update(&changes.stdout);
    }
    let mut untracked =
        listed_files(&["ls-files", "--others", "--exclude-standard", "-z"]).unwrap_or_default();
    untracked.sort();
    for name in untracked {
        digest.update(&name);
        digest.update(fs::read(root().join(&name)).unwrap_or_default());
    }
    hex(&digest.finalize())
}

pub fn file_digests() -> Option<Digests> {
    let names = listed_files(&[
        "ls-files",
        "--cached",
        "--others",
        "--exclude-standard",
        "-z",
    ])?;
    let digest = |name: String| {
        let content = fs::read(root().join(&name));
        let known = content.map_or_else(
            |_| "missing".to_owned(),
            |bytes| hex(&Sha256::digest(bytes)),
        );
        (name, known)
    };
    Some(names.into_iter().map(digest).collect())
}

pub fn input_key(check: &Check, digests: &Digests) -> Option<(String, String)> {
    if check.inputs.is_empty() {
        return None;
    }
    let mut key = Sha256::new();
    key.update(check.command.join("\0"));
    key.update(check.folder.to_string_lossy().as_bytes());
    key.update(env::var("DATABASE_URL").unwrap_or_default());
    let used = digests
        .iter()
        .filter(|(name, _)| check.inputs.iter().any(|input| name.starts_with(input)));
    for (name, digest) in used {
        key.update(format!("{name}\0{digest}\0"));
    }
    Some((check.name.clone(), hex(&key.finalize())))
}

pub fn wants_fresh_run() -> bool {
    env::var("VERIFY_NO_CACHE").is_ok_and(|value| value == "1")
        || env::var("CI").is_ok_and(|value| !value.is_empty())
}

fn seconds(time: SystemTime) -> f64 {
    time.duration_since(UNIX_EPOCH)
        .unwrap_or_default()
        .as_secs_f64()
}

pub fn write_clock(
    began: SystemTime,
    ended: Option<SystemTime>,
    stamp: Option<SystemTime>,
) -> io::Result<()> {
    let clock = serde_json::json!([seconds(began), ended.map(seconds), stamp.map(seconds)]);
    fs::write(state("clock.json"), clock.to_string())
}

pub fn retouch_files_edited_during_last_run(digests: Option<&Digests>) -> Option<SystemTime> {
    let clock = fs::read_to_string(state("clock.json")).ok()?;
    let (began, ended, own_stamp): (f64, Option<f64>, Option<f64>) =
        serde_json::from_str(&clock).ok()?;
    let is_own_stamp = |time: f64| own_stamp.is_some_and(|stamp| (time - stamp).abs() < 1e-6);
    let now = seconds(SystemTime::now());
    let (first, last) = (began.floor(), ended.unwrap_or(now).floor());
    let stamp = UNIX_EPOCH + Duration::from_secs_f64(now.max(last + 1.0));
    let mut newest = None;
    for name in digests?.keys() {
        let path = root().join(name);
        let Ok(modified) = fs::metadata(&path).and_then(|metadata| metadata.modified()) else {
            continue;
        };
        let modified = seconds(modified);
        if (first..=last).contains(&modified.floor())
            && !is_own_stamp(modified)
            && File::open(&path)
                .and_then(|file| file.set_modified(stamp))
                .is_ok()
        {
            newest = Some(stamp);
        }
    }
    newest
}
