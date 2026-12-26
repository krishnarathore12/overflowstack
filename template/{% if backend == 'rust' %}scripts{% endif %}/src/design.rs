use std::fs;

use serde_json::{Map, Value};

use crate::project::{Outcome, root};

const KEY: &str = "design";
pub const NOT_APPROVED: &str = "none";
const VALUES: &[&str] = &[NOT_APPROVED, "approved", "stock"];
pub const SAMPLE_FEATURE: &str = "notes";
pub const BUILD_IT_FIRST: &str = "Build the design system first with the design-system skill, and show it to the user. \
    The user approves it with `make design-approved`, or with `make design-approved stock=1` for the plain shadcn look.";

fn settings() -> Result<Map<String, Value>, String> {
    let Ok(text) = fs::read_to_string(root().join("app.json")) else {
        return Ok(Map::new());
    };
    match serde_json::from_str(&text) {
        Ok(Value::Object(settings)) => Ok(settings),
        Ok(_) => {
            Err("app.json must hold a JSON object, such as {\"name\": \"My App\"}.".to_owned())
        }
        Err(broken) => Err(format!(
            "app.json is not valid JSON ({broken}). Fix it, then run the command again."
        )),
    }
}

pub fn state() -> Result<Option<String>, String> {
    let settings = settings()?;
    let Some(value) = settings.get(KEY) else {
        return Ok(None);
    };
    match value.as_str() {
        Some(known) if VALUES.contains(&known) => Ok(Some(known.to_owned())),
        _ => {
            let shown: Vec<String> = VALUES.iter().map(|known| format!("\"{known}\"")).collect();
            Err(format!(
                "app.json has \"{KEY}\": {value}, which is not a known value. Use one of {}: \
                the user sets it with `make design-approved` or `make design-approved stock=1`.",
                shown.join(", ")
            ))
        }
    }
}

pub fn approve(words: &[&str]) -> Outcome {
    let stock = words.contains(&"--stock");
    let value = if stock { "stock" } else { "approved" };
    let mut settings = match settings() {
        Ok(settings) => settings,
        Err(problem) => {
            println!("{problem}");
            return Ok(1);
        }
    };
    if settings.get(KEY).and_then(Value::as_str) == Some(value) {
        println!("app.json already has \"{KEY}\": \"{value}\".");
        return Ok(0);
    }
    settings.insert(KEY.to_owned(), Value::from(value));
    let text = serde_json::to_string_pretty(&Value::Object(settings))?;
    fs::write(root().join("app.json"), text + "\n")?;
    let look = if stock {
        "the plain shadcn look"
    } else {
        "the design system"
    };
    println!(
        "Recorded in app.json: \"{KEY}\": \"{value}\". The user approved {look}, so `make feature` works now."
    );
    Ok(0)
}
