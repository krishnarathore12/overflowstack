mod cache;
mod checks;
mod runner;

use std::collections::{BTreeMap, BTreeSet};
use std::error::Error;
use std::fs;
use std::process::Command;
use std::time::{Instant, SystemTime};

use serde_json::{Value, json};

use crate::project::{Outcome, option, root};
use cache::{fingerprint, state};
use checks::Check;
use runner::Finished;

const TAIL_LINES: usize = 40;
const REMEMBERED_PASSES: usize = 30;
const STOP_AND_TELL: &str =
    "If the check itself is wrong, stop and tell the user instead of working around it.";

type Passes = BTreeMap<String, Vec<String>>;

fn report_failure(check: &Check, output: &str) -> Result<(), Box<dyn Error>> {
    let lines: Vec<&str> = output.trim_end().lines().collect();
    let hidden = lines.len().saturating_sub(TAIL_LINES);
    if hidden > 0 {
        fs::write(state(&format!("{}.log", check.name)), output)?;
        println!(
            "       ... {hidden} earlier lines are in .verify/{}.log",
            check.name
        );
    }
    for line in &lines[hidden..] {
        println!("       {line}");
    }
    if !check.hint.is_empty() {
        println!("       What to do: {} {STOP_AND_TELL}", check.hint);
    }
    Ok(())
}

fn remember(passes: &mut Passes, name: &str, key: &str, passed: bool) {
    let keys = passes.entry(name.to_owned()).or_default();
    keys.retain(|known| known != key);
    if passed {
        keys.push(key.to_owned());
    }
    let extra = keys.len().saturating_sub(REMEMBERED_PASSES);
    keys.drain(..extra);
}

fn rounded(seconds: f64) -> f64 {
    (seconds * 100.0).round() / 100.0
}

fn local_time() -> String {
    let done = Command::new("date").arg("+%Y-%m-%dT%H:%M:%S%z").output();
    done.map(|output| String::from_utf8_lossy(&output.stdout).trim().to_owned())
        .unwrap_or_default()
}

struct Summary {
    results: Vec<Value>,
    failed: Vec<String>,
    unchanged: usize,
}

fn report(
    selected: &[Check],
    unchanged: &BTreeSet<String>,
    keys: &BTreeMap<String, String>,
    passes: &mut Passes,
    running: &runner::Running,
) -> Result<Summary, Box<dyn Error>> {
    let mut summary = Summary {
        results: Vec::new(),
        failed: Vec::new(),
        unchanged: unchanged.len(),
    };
    for check in selected {
        let name = &check.name;
        if unchanged.contains(name) {
            summary
                .results
                .push(json!({ "name": name, "exit": 0, "seconds": 0.0, "unchanged": true }));
            println!("ok     {name:<26} unchanged since it last passed");
            continue;
        }
        let Finished {
            exit,
            seconds,
            output,
        } = running.wait_for(name);
        summary
            .results
            .push(json!({ "name": name, "exit": exit, "seconds": rounded(seconds) }));
        let word = if exit == 0 { "ok  " } else { "FAIL" };
        println!("{word}   {name:<26} {seconds:5.1}s");
        if let Some(key) = keys.get(name) {
            remember(passes, name, key, exit == 0);
        }
        if exit != 0 {
            summary.failed.push(name.clone());
            report_failure(check, &output)?;
        }
    }
    Ok(summary)
}

fn select(mode: &str, only: &[&str]) -> Result<Vec<Check>, String> {
    let available = checks::all().map_err(|problem| problem.to_string())?;
    let known: Vec<String> = available.iter().map(|check| check.name.clone()).collect();
    let unknown: Vec<&str> = only
        .iter()
        .copied()
        .filter(|name| !known.iter().any(|check| check == name))
        .collect();
    let selected: Vec<Check> = available
        .into_iter()
        .filter(|check| {
            if only.is_empty() {
                check.runs_in(mode)
            } else {
                only.contains(&check.name.as_str())
            }
        })
        .collect();
    if unknown.is_empty() && !selected.is_empty() {
        return Ok(selected);
    }
    let shown = if unknown.is_empty() {
        "(none given)".to_owned()
    } else {
        unknown.join(", ")
    };
    Err(format!(
        "Unknown check: {shown}. Available: {}",
        known.join(", ")
    ))
}

fn run(mode: &str, only: &[&str]) -> Outcome {
    let selected = match select(mode, only) {
        Ok(selected) => selected,
        Err(problem) => {
            println!("{problem}");
            return Ok(2);
        }
    };
    fs::create_dir_all(root().join(".verify"))?;
    let tree = fingerprint();
    let started = Instant::now();
    let began = SystemTime::now();
    let digests = cache::file_digests();
    let newest_stamp = cache::retouch_files_edited_during_last_run(digests.as_ref());
    cache::write_clock(began, None, newest_stamp)?;
    let keys: BTreeMap<String, String> = digests
        .iter()
        .flat_map(|digests| {
            selected
                .iter()
                .filter_map(|check| cache::input_key(check, digests))
        })
        .collect();
    let mut passes: Passes = fs::read_to_string(state("passes.json"))
        .ok()
        .and_then(|text| serde_json::from_str(&text).ok())
        .unwrap_or_default();
    let may_skip = only.is_empty() && !cache::wants_fresh_run();
    let skippable: BTreeSet<&str> = selected
        .iter()
        .filter(|check| mode == "fast" || check.skips_in_full)
        .map(|check| check.name.as_str())
        .collect();
    let unchanged: BTreeSet<String> = keys
        .iter()
        .filter(|(name, key)| {
            may_skip
                && skippable.contains(name.as_str())
                && passes.get(*name).is_some_and(|known| known.contains(key))
        })
        .map(|(name, _)| name.clone())
        .collect();
    let to_run = selected
        .iter()
        .filter(|check| !unchanged.contains(&check.name))
        .cloned()
        .collect();
    let running = runner::start(to_run);
    let Summary {
        results,
        failed,
        unchanged,
    } = report(&selected, &unchanged, &keys, &mut passes, &running)?;
    if !keys.is_empty() {
        fs::write(
            state("passes.json"),
            serde_json::to_string_pretty(&passes)? + "\n",
        )?;
    }
    let total = started.elapsed().as_secs_f64();
    cache::write_clock(
        began,
        Some(newest_stamp.map_or_else(SystemTime::now, |stamp| stamp.max(SystemTime::now()))),
        newest_stamp,
    )?;
    let recorded = if only.is_empty() { mode } else { "partial" };
    let record = json!({
        "mode": recorded,
        "ok": failed.is_empty(),
        "tree": tree,
        "finished": local_time(),
        "seconds": rounded(total),
        "checks": results,
    });
    fs::write(
        state("last.json"),
        serde_json::to_string_pretty(&record)? + "\n",
    )?;
    if !failed.is_empty() {
        let _ = fs::remove_file(state("green"));
        let count = format!("{} of {}", failed.len(), selected.len());
        println!(
            "\nNOT VERIFIED: {count} checks failed in {total:.1}s: {}",
            failed.join(", ")
        );
        return Ok(1);
    }
    if only.is_empty() && !tree.is_empty() {
        fs::write(state("green"), format!("{tree}\n"))?;
    }
    let skipped = if unchanged > 0 {
        format!(", {unchanged} unchanged since they last passed")
    } else {
        String::new()
    };
    println!(
        "\nVerified: {} checks passed in {total:.1}s ({recorded}{skipped}). Evidence: .verify/last.json",
        selected.len()
    );
    Ok(0)
}

pub fn command(words: &[&str]) -> Outcome {
    let only: Vec<&str> = option(words, "--only")
        .unwrap_or_default()
        .split(',')
        .map(str::trim)
        .filter(|name| !name.is_empty())
        .collect();
    match words.first() {
        Some(&"fingerprint") => println!("{}", fingerprint()),
        Some(&"list") => {
            for check in checks::all()? {
                println!("{:<26} {}", check.name, check.modes.join("+"));
            }
        }
        Some(&mode @ ("fast" | "full")) => return run(mode, &only),
        _ => return Err("Use: verify fast, full, fingerprint or list".into()),
    }
    Ok(0)
}
