use std::env::temp_dir;
use std::error::Error;
use std::fs;
use std::path::Path;
use std::process::id;
use std::thread;

use crate::project::{Outcome, all_output, backend, command, frontend, root, shown};

fn generate(words: &[&str], folder: &Path) -> Result<String, String> {
    let done = command(words, folder)
        .output()
        .map_err(|problem| problem.to_string())?;
    if done.status.success() {
        return Ok(String::from_utf8_lossy(&done.stdout).into_owned());
    }
    Err(format!(
        "could not regenerate the API contract: {}\n{}",
        words.join(" "),
        all_output(&done)
    ))
}

fn document_from_code() -> Result<String, String> {
    generate(
        &[
            "cargo", "run", "--quiet", "--locked", "-p", "api", "--bin", "openapi",
        ],
        &backend(),
    )
}

fn types_from_document() -> Result<String, String> {
    let target = temp_dir().join(format!("overflowstack-schema-{}.d.ts", id()));
    let generator = frontend().join("node_modules/.bin/openapi-typescript");
    let (generator, document) = (generator.to_string_lossy(), backend().join("openapi.json"));
    let words = [
        &*generator,
        &*document.to_string_lossy(),
        "-o",
        &*target.to_string_lossy(),
    ];
    generate(&words, &frontend())?;
    let types = fs::read_to_string(&target).map_err(|problem| problem.to_string());
    let _ = fs::remove_file(&target);
    types
}

pub fn check() -> Outcome {
    let types = thread::spawn(types_from_document);
    let document = document_from_code()?;
    let types = types
        .join()
        .map_err(|_| Box::<dyn Error>::from("the type generator crashed"))??;
    let expected = [
        (root().join("backend/openapi.json"), document),
        (root().join("frontend/src/lib/api/schema.d.ts"), types),
    ];
    let stale: Vec<_> = expected
        .iter()
        .filter(|(path, fresh)| fs::read_to_string(path).ok().as_ref() != Some(fresh))
        .collect();
    for (path, _) in &stale {
        println!("out of date: {}", shown(path));
    }
    if stale.is_empty() {
        println!("API contract is up to date");
        return Ok(0);
    }
    println!("The backend API and the frontend types disagree. Run `make api-types`.");
    Ok(1)
}
