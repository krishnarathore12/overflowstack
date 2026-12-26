use std::fs;
use std::path::Path;

use serde_json::{Map, Value, json};

use crate::project::{Outcome, option, root};

const DEFAULT_REQUESTS: usize = 20;
const SHOWN_ELSEWHERE: &[&str] = &[
    "timestamp",
    "level",
    "logger",
    "event",
    "request_id",
    "exception",
];
const NO_REQUEST: &str = "outside a request";
const SOURCES: &[&str] = &["dev", "e2e", "fuzz"];

type Line = Map<String, Value>;
type Group = (String, Vec<Line>);

fn text(line: &Line, name: &str) -> String {
    match line.get(name) {
        None | Some(Value::Null) => String::new(),
        Some(Value::String(text)) => text.clone(),
        Some(other) => other.to_string(),
    }
}

fn read_requests(path: &Path) -> Vec<Group> {
    let mut groups: Vec<Group> = Vec::new();
    for source in [path.with_extension("jsonl.1"), path.to_owned()] {
        let content = fs::read_to_string(&source).unwrap_or_default();
        for (number, raw) in content.lines().enumerate() {
            let parsed = serde_json::from_str::<Value>(raw)
                .ok()
                .and_then(|value| value.as_object().cloned());
            let line =
                parsed.unwrap_or_else(|| Line::from_iter([("event".to_owned(), json!(raw))]));
            let id = Some(text(&line, "request_id")).filter(|id| !id.is_empty());
            let id = id.unwrap_or_else(|| format!("{NO_REQUEST} {}:{number}", source.display()));
            match groups.iter_mut().rev().find(|(known, _)| *known == id) {
                Some((_, lines)) => lines.push(line),
                None => groups.push((id, vec![line])),
            }
        }
    }
    groups
}

fn is_frame(line: &str) -> bool {
    let trimmed = line.trim_start();
    line.starts_with(' ')
        && trimmed
            .split_once(": ")
            .is_some_and(|(number, _)| number.parse::<u32>().is_ok())
}

fn own_frames(trace: &str) -> Vec<String> {
    let lines: Vec<&str> = trace.lines().collect();
    let (mut shown, mut hidden) = (Vec::new(), 0);
    let mut position = 0;
    while let Some(line) = lines.get(position) {
        position += 1;
        if !is_frame(line) {
            shown.push((*line).to_owned());
            continue;
        }
        let place = lines
            .get(position)
            .filter(|next| next.trim_start().starts_with("at "));
        position += usize::from(place.is_some());
        match place {
            Some(place) if place.contains("crates/") && !place.contains("/registry/") => {
                let name = line
                    .trim_start()
                    .split_once(": ")
                    .map_or(*line, |(_, name)| name);
                shown.push(format!("{name} {}", place.trim_start()));
            }
            _ => hidden += 1,
        }
    }
    if hidden > 0 {
        shown.push(format!(
            "({hidden} library frames hidden; the full trace is in the log file)"
        ));
    }
    shown
}

fn describe(line: &Line) -> Vec<String> {
    let time: String = text(line, "timestamp").chars().skip(11).take(12).collect();
    if text(line, "event") == "request" {
        let [status, method, path, route, duration, queries] = [
            "status",
            "method",
            "path",
            "route",
            "duration_ms",
            "queries",
        ]
        .map(|name| text(line, name));
        let template = if route.is_empty() || route == path {
            String::new()
        } else {
            format!(" ({route})")
        };
        return vec![format!(
            "{time} {status} {method} {path}{template} {duration}ms queries={queries}"
        )];
    }
    let details: Vec<String> = line
        .keys()
        .filter(|name| !SHOWN_ELSEWHERE.contains(&name.as_str()))
        .map(|name| format!("{name}={}", text(line, name)))
        .collect();
    let head = format!(
        "{time} {} {} {}",
        text(line, "level"),
        text(line, "event"),
        details.join(" ")
    );
    let frames = own_frames(&text(line, "exception"));
    [
        vec![head.trim_end().to_owned()],
        frames.iter().map(|frame| format!("  {frame}")).collect(),
    ]
    .concat()
}

pub fn command(words: &[&str]) -> Outcome {
    let source = option(words, "--source").unwrap_or("dev");
    if !SOURCES.contains(&source) {
        return Err(format!("source is one of: {}", SOURCES.join(", ")).into());
    }
    let last = option(words, "--last").map_or(Ok(DEFAULT_REQUESTS), str::parse)?;
    let wanted: Vec<&str> = option(words, "--request")
        .unwrap_or_default()
        .split(',')
        .filter(|id| !id.is_empty())
        .collect();
    let route = option(words, "--route");
    let only_errors = words.contains(&"--errors");
    let path = root().join(format!(".logs/{source}.jsonl"));
    if !path.is_file() {
        println!(
            "No log yet at .logs/{source}.jsonl. `make dev` writes the dev log and the browser tests write the e2e log."
        );
        return Ok(1);
    }
    let found: Vec<Group> = read_requests(&path)
        .into_iter()
        .filter(|(id, _)| wanted.is_empty() || wanted.iter().any(|start| id.starts_with(start)))
        .filter(|(_, lines)| {
            route.is_none_or(|route| {
                lines
                    .iter()
                    .any(|line| text(line, "route") == route || text(line, "path") == route)
            })
        })
        .filter(|(_, lines)| {
            !only_errors || lines.iter().any(|line| text(line, "level") == "error")
        })
        .collect();
    if found.is_empty() {
        println!("Nothing in .logs/{source}.jsonl matches.");
        return Ok(0);
    }
    let earlier = found.len().saturating_sub(last);
    for (id, lines) in &found[earlier..] {
        println!(
            "[{}]",
            if id.starts_with(NO_REQUEST) {
                NO_REQUEST
            } else {
                id
            }
        );
        for shown in lines.iter().flat_map(describe) {
            println!("  {shown}");
        }
    }
    if earlier > 0 {
        println!(
            "{earlier} earlier matches not shown. Add last={} to see them.",
            found.len()
        );
    }
    Ok(0)
}

#[cfg(test)]
mod tests {
    use super::own_frames;

    #[test]
    fn only_frames_from_this_project_are_shown() {
        let trace = "   0: std::panicking::begin\n             at /rustc/abc/library/std/src/panicking.rs:1:1\n   \
            1: notes::service::create_note\n             at ./crates/features/notes/src/service.rs:41:9\n   \
            2: tokio::runtime::run\nplanted crash";
        assert_eq!(
            own_frames(trace),
            [
                "notes::service::create_note at ./crates/features/notes/src/service.rs:41:9",
                "planted crash",
                "(2 library frames hidden; the full trace is in the log file)"
            ]
        );
    }
}
