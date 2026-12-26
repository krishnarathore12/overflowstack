use std::collections::BTreeMap;

use serde_json::Value;

use crate::project::{Outcome, all_output, backend, command};

fn text<'a>(value: &'a Value, field: &str) -> &'a str {
    value[field].as_str().unwrap_or_default()
}

fn layer(manifest: &str) -> &'static str {
    let folder = manifest.replace('\\', "/");
    if folder.contains("/crates/features/") {
        "feature"
    } else if folder.contains("/crates/shared/") {
        "shared"
    } else if folder.contains("/crates/rules/") {
        "rules"
    } else {
        "api"
    }
}

fn problem(from: (&str, &str), to: (&str, &str), only_for_tests: bool) -> Option<String> {
    let (name, used) = (from.0, to.0);
    match (from.1, to.1) {
        ("rules", _) if !only_for_tests => Some(format!(
            "`rules` uses `{used}`. It holds pure business rules and uses no other package, so that they can be proved. \
            Pass the values in as arguments."
        )),
        ("feature", "feature") => Some(format!(
            "feature `{name}` uses feature `{used}`. Move the shared code to crates/shared."
        )),
        ("shared", "feature") => Some(format!(
            "`shared` uses feature `{used}`. Move the shared code to crates/shared."
        )),
        ("feature" | "shared", "api") => Some(format!(
            "`{name}` uses `{used}`. Only the program itself may use it."
        )),
        _ => None,
    }
}

pub fn check() -> Outcome {
    let done = command(
        &[
            "cargo",
            "metadata",
            "--format-version=1",
            "--no-deps",
            "--offline",
        ],
        &backend(),
    )
    .output()?;
    if !done.status.success() {
        return Err(format!("Could not read the packages:\n{}", all_output(&done)).into());
    }
    let metadata: Value = serde_json::from_slice(&done.stdout)?;
    let empty = Vec::new();
    let packages = metadata["packages"].as_array().unwrap_or(&empty);
    let layers: BTreeMap<&str, &str> = packages
        .iter()
        .map(|package| (text(package, "name"), layer(text(package, "manifest_path"))))
        .collect();
    let mut findings = Vec::new();
    for package in packages {
        let from = text(package, "name");
        for dependency in package["dependencies"].as_array().unwrap_or(&empty) {
            let to = text(dependency, "name");
            let only_for_tests = text(dependency, "kind") == "dev";
            let used = layers.get(to).copied().unwrap_or("outside");
            findings.extend(problem((from, layers[from]), (to, used), only_for_tests));
        }
    }
    for finding in &findings {
        println!("{finding}");
    }
    Ok(u8::from(!findings.is_empty()))
}
