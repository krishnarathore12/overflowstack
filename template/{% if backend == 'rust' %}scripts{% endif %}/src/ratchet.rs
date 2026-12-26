mod migrations;
mod rules;

use std::collections::{BTreeMap, BTreeSet};
use std::env;
use std::error::Error;
use std::fs;
use std::path::Path;

use regex::{Regex, RegexBuilder};
use serde_json::Value;

use crate::project::{Outcome, git_text, option, read, root};
use rules::{
    CHECKER_CONFIG, CODE_SUFFIXES, DESIGN_SYSTEM, HIGHER_IS_WEAKER, HUMAN_OWNED, LOWER_IS_WEAKER,
    MARKERS, MIGRATIONS, NOT_COUNTED, SNAPSHOT_FLAGS, TEST_DEFINITIONS, TEST_FILES, TURNED_OFF,
};

const ADVICE: &str = "What to do: remove the weakening and fix the cause in the code. \
    If a test or a check is itself wrong, stop and tell the user. \
    Only a human accepts a justified exception, by adding the `ratchet-override` label to the pull request.";

type Changes = BTreeMap<String, char>;
type Found = Result<Vec<String>, Box<dyn Error>>;

fn resolve_base(requested: &str) -> Option<String> {
    let commit = |name: &str| {
        git_text(&["rev-parse", "--verify", "-q", name])
            .trim()
            .to_owned()
    };
    if commit("HEAD").is_empty() {
        return None;
    }
    let candidates = if requested.is_empty() {
        vec!["origin/main", "main"]
    } else {
        vec![requested]
    };
    let known = candidates.into_iter().find(|name| !commit(name).is_empty());
    let Some(candidate) = known else {
        return Some("HEAD".to_owned());
    };
    let shared = git_text(&["merge-base", candidate, "HEAD"])
        .trim()
        .to_owned();
    Some(if shared.is_empty() {
        candidate.to_owned()
    } else {
        shared
    })
}

fn changed_files(base: &str) -> Changes {
    let compared = git_text(&["diff", "--name-status", "--no-renames", base]);
    let listed = compared.lines().filter_map(|line| line.split_once('\t'));
    let mut changes: Changes = listed
        .map(|(status, path)| (path.to_owned(), status.chars().next().unwrap_or('M')))
        .collect();
    let untracked = git_text(&["ls-files", "--others", "--exclude-standard"]);
    changes.extend(untracked.lines().map(|path| (path.to_owned(), 'A')));
    changes
}

fn glob(pattern: &str, text: &str) -> bool {
    match pattern.split_once('*') {
        None => pattern == text,
        Some((start, rest)) => text.strip_prefix(start).is_some_and(|left| {
            left.char_indices()
                .map(|(at, _)| at)
                .chain([left.len()])
                .any(|at| glob(rest, &left[at..]))
        }),
    }
}

fn matches(path: &str, patterns: &[&str]) -> bool {
    let name = path.rsplit('/').next().unwrap_or(path);
    patterns
        .iter()
        .any(|pattern| glob(pattern, path) || glob(pattern, name))
}

fn before(base: &str, path: &str) -> String {
    git_text(&["show", &format!("{base}:{path}")])
}

fn pattern(text: &str) -> Result<Regex, regex::Error> {
    RegexBuilder::new(text).multi_line(true).build()
}

struct Versions {
    path: String,
    old: String,
    new: String,
}

impl Versions {
    fn of(base: &str, path: &str) -> Self {
        Self {
            path: path.to_owned(),
            old: before(base, path),
            new: read(path),
        }
    }

    fn delta(&self, regex: &Regex) -> i64 {
        let count = |text: &str| i64::try_from(regex.find_iter(text).count()).unwrap_or(i64::MAX);
        count(&self.new) - count(&self.old)
    }

    fn added_lines(&self) -> String {
        let old: BTreeSet<&str> = self.old.lines().collect();
        self.new
            .lines()
            .filter(|line| !old.contains(line))
            .collect::<Vec<_>>()
            .join("\n")
    }
}

fn marker_findings(files: &[Versions]) -> Found {
    let mut findings = Vec::new();
    for (label, suffixes, expression) in MARKERS {
        let regex = pattern(expression)?;
        let deltas: Vec<(&str, i64)> = files
            .iter()
            .filter(|file| !matches(&file.path, NOT_COUNTED))
            .filter(|file| suffixes.iter().any(|suffix| file.path.ends_with(suffix)))
            .map(|file| (file.path.as_str(), file.delta(&regex)))
            .collect();
        let net: i64 = deltas.iter().map(|(_, delta)| delta).sum();
        if net > 0 {
            let places: Vec<String> = deltas
                .iter()
                .filter(|(_, delta)| *delta > 0)
                .map(|(path, delta)| format!("{path} (+{delta})"))
                .collect();
            findings.push(format!(
                "new {label}: {net} more than on the base branch, in {}",
                places.join(", ")
            ));
        }
    }
    Ok(findings)
}

fn test_findings(files: &[Versions], changes: &Changes) -> Found {
    let mut findings: Vec<String> = changes
        .iter()
        .filter(|(path, status)| **status == 'D' && matches(path, TEST_FILES))
        .map(|(path, _)| format!("test file deleted: {path}"))
        .collect();
    let mut removed = 0;
    let mut shrunk = Vec::new();
    for (suffixes, expression) in TEST_DEFINITIONS {
        let regex = pattern(expression)?;
        for file in files {
            let holds_tests = file.path.ends_with(".rs") || matches(&file.path, TEST_FILES);
            if !holds_tests || !suffixes.iter().any(|suffix| file.path.ends_with(suffix)) {
                continue;
            }
            let delta = file.delta(&regex);
            removed += delta;
            if delta < 0 {
                shrunk.push(format!("{} ({delta})", file.path));
            }
        }
    }
    if removed < 0 {
        findings.push(format!(
            "fewer tests than on the base branch ({removed}): {}",
            shrunk.join(", ")
        ));
    }
    Ok(findings)
}

fn numbers(regex: &Regex, text: &str) -> BTreeMap<String, f64> {
    regex
        .captures_iter(text)
        .filter_map(|found| Some((found[1].to_owned(), found[2].parse().ok()?)))
        .collect()
}

fn config_findings(files: &[Versions]) -> Found {
    let (snapshots, turned_off) = (pattern(SNAPSHOT_FLAGS)?, pattern(TURNED_OFF)?);
    let limits = [
        (pattern(LOWER_IS_WEAKER)?, -1.0),
        (pattern(HIGHER_IS_WEAKER)?, 1.0),
    ];
    let mut findings = Vec::new();
    for file in files {
        let is_code = CODE_SUFFIXES
            .iter()
            .any(|suffix| file.path.ends_with(suffix));
        if is_code && !matches(&file.path, CHECKER_CONFIG)
            || matches(
                &file.path,
                &["scripts/*", "*.lock", "pnpm-lock.yaml", "*.md"],
            )
        {
            continue;
        }
        if snapshots.is_match(&file.added_lines()) {
            findings.push(format!("snapshot-rewriting flag added in {}", file.path));
        }
        if file.path.ends_with(".toml") && !file.old.is_empty() && file.delta(&turned_off) > 0 {
            findings.push(format!("lint rule turned off in {}", file.path));
        }
        for (regex, weaker) in &limits {
            let old = numbers(regex, &file.old);
            for (name, value) in numbers(regex, &file.new) {
                if let Some(previous) = old
                    .get(&name)
                    .filter(|previous| (value - *previous) * weaker > 0.0)
                {
                    findings.push(format!(
                        "threshold loosened in {}: {name} {previous} -> {value}",
                        file.path
                    ));
                }
            }
        }
    }
    Ok(findings)
}

fn path_findings(changes: &Changes) -> Vec<String> {
    let mut findings = Vec::new();
    for (path, status) in changes {
        if matches!(status, 'M' | 'D') && matches(path, MIGRATIONS) {
            findings.push(format!(
                "migration already on the base branch was changed: {path}. Add a new migration instead"
            ));
        }
        if matches(path, HUMAN_OWNED) {
            findings.push(format!("human-owned acceptance test changed: {path}"));
        }
    }
    findings
}

fn cargo_packages(text: &str) -> BTreeSet<String> {
    let Ok(manifest) = text.parse::<toml::Table>() else {
        return BTreeSet::new();
    };
    let shared = manifest
        .get("workspace")
        .and_then(|workspace| workspace.get("dependencies"));
    let own =
        ["dependencies", "dev-dependencies", "build-dependencies"].map(|name| manifest.get(name));
    let tables = [vec![shared], own.to_vec()].concat();
    tables
        .into_iter()
        .flatten()
        .filter_map(toml::Value::as_table)
        .flatten()
        .filter(|(_, wanted)| wanted.get("path").is_none() && wanted.get("workspace").is_none())
        .map(|(name, _)| name.clone())
        .collect()
}

fn node_packages(text: &str) -> BTreeSet<String> {
    let manifest: Value = serde_json::from_str(text).unwrap_or_default();
    ["dependencies", "devDependencies"]
        .iter()
        .filter_map(|name| manifest[name].as_object())
        .flat_map(|packages| packages.keys().cloned())
        .collect()
}

fn design_value(text: &str) -> String {
    if text.trim().is_empty() {
        return "not set".to_owned();
    }
    match serde_json::from_str::<Value>(text) {
        Ok(settings) => settings
            .get("design")
            .map_or_else(|| "not set".to_owned(), Value::to_string),
        Err(_) => "unreadable".to_owned(),
    }
}

fn design_findings(files: &[Versions]) -> Vec<String> {
    files
        .iter()
        .filter(|file| file.path == "app.json")
        .map(|file| (design_value(&file.old), design_value(&file.new)))
        .filter(|(old, new)| old != "not set" && old != "unreadable" && new == "not set")
        .map(|(old, _)| {
            format!(
                "app.json no longer has \"design\" (it was {old} on the base branch), which turns the design gate off. \
                Put it back. Only the user changes it, with `make design-approved`"
            )
        })
        .collect()
}

fn paths_matching<'a>(files: &'a [Versions], patterns: &[&str]) -> Vec<&'a str> {
    files
        .iter()
        .map(|file| file.path.as_str())
        .filter(|path| matches(path, patterns))
        .collect()
}

fn notes(files: &[Versions]) -> Vec<String> {
    let mut listed = Vec::new();
    let config = paths_matching(files, CHECKER_CONFIG);
    if !config.is_empty() {
        listed.push(format!(
            "checker configuration changed, read these before merging: {}",
            config.join(", ")
        ));
    }
    let design = paths_matching(files, DESIGN_SYSTEM);
    if !design.is_empty() {
        listed.push(format!(
            "design system changed, look at /design in light and dark before merging: {}",
            design.join(", ")
        ));
    }
    for file in files.iter().filter(|file| file.path == "app.json") {
        let (old, new) = (design_value(&file.old), design_value(&file.new));
        if old != new {
            listed.push(format!(
                "the design approval in app.json changed from {old} to {new}. \
                Only the user approves the design system: confirm they did"
            ));
        }
    }
    for file in files {
        let packages = match Path::new(&file.path)
            .file_name()
            .and_then(|name| name.to_str())
        {
            Some("Cargo.toml") => cargo_packages,
            Some("package.json") => node_packages,
            _ => continue,
        };
        let old = packages(&file.old);
        let added: Vec<String> = packages(&file.new).difference(&old).cloned().collect();
        if !added.is_empty() {
            let names = added.join(", ");
            listed.push(format!(
                "new packages in {}, confirm each one is real and wanted: {names}",
                file.path
            ));
        }
    }
    listed
}

pub fn check(words: &[&str]) -> Outcome {
    let from_environment = env::var("RATCHET_BASE").unwrap_or_default();
    let Some(base) = resolve_base(option(words, "--base").unwrap_or(&from_environment)) else {
        println!("ratchet: no commits yet, nothing to compare");
        return Ok(0);
    };
    let changes = changed_files(&base);
    let files: Vec<Versions> = changes
        .keys()
        .map(|path| Versions::of(&base, path))
        .collect();
    let findings = [
        marker_findings(&files)?,
        test_findings(&files, &changes)?,
        config_findings(&files)?,
        path_findings(&changes),
        migrations::data_loss_findings(&changes)?,
        design_findings(&files),
    ]
    .concat();
    let short = git_text(&["rev-parse", "--short", &base]).trim().to_owned();
    let mut lines = vec![format!(
        "ratchet: {} changed files compared with {short}",
        changes.len()
    )];
    lines.extend(findings.iter().map(|finding| format!("FAIL  {finding}")));
    lines.extend(notes(&files).iter().map(|note| format!("NOTE  {note}")));
    let overridden =
        !findings.is_empty() && env::var("RATCHET_OVERRIDE").is_ok_and(|value| value == "1");
    if overridden {
        lines.push(
            "OVERRIDE  accepted by the ratchet-override label; the findings above still stand on record".to_owned(),
        );
    } else if !findings.is_empty() {
        lines.push(ADVICE.to_owned());
    }
    let report = lines.join("\n") + "\n";
    fs::create_dir_all(root().join(".verify"))?;
    fs::write(root().join(".verify/ratchet.txt"), &report)?;
    print!("{report}");
    Ok(u8::from(!findings.is_empty() && !overridden))
}

#[cfg(test)]
mod tests {
    use super::{cargo_packages, matches};

    #[test]
    fn patterns_match_whole_paths_and_file_names() {
        assert!(matches(
            "backend/proofs/acceptance/Paging.lean",
            &["*/acceptance/*"]
        ));
        assert!(matches("frontend/src/a/b.test.tsx", &["*.test.tsx"]));
        assert!(!matches("frontend/src/acceptance.ts", &["*/acceptance/*"]));
    }

    #[test]
    fn only_packages_from_outside_are_listed() {
        let manifest = "[workspace.dependencies]\naxum = \"1\"\nnotes = { path = \"x\" }\n\
            [dependencies]\nserde.workspace = true\n[dev-dependencies]\ntower = \"1\"\n";
        assert_eq!(
            cargo_packages(manifest).into_iter().collect::<Vec<_>>(),
            ["axum", "tower"]
        );
    }
}
