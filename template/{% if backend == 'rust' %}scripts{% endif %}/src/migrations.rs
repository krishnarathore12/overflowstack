use crate::project::{Outcome, all_output, command, git_text, root};

pub fn report(words: &[&str]) -> Outcome {
    let base = words.first().copied().unwrap_or("origin/main");
    println!("## Migration safety");
    let added = git_text(&[
        "diff",
        "--name-only",
        "--diff-filter=A",
        base,
        "--",
        "backend/migrations",
    ]);
    let files: Vec<&str> = added
        .lines()
        .filter(|path| path.ends_with(".sql") && !path.ends_with(".down.sql"))
        .collect();
    if files.is_empty() {
        println!("No new migrations in this change.");
        return Ok(0);
    }
    println!("New migrations: {}", files.join(", "));
    let linted = command(
        &[vec!["npx", "--yes", "squawk-cli"], files].concat(),
        &root(),
    )
    .output()?;
    let findings = all_output(&linted);
    let shown = if findings.trim().is_empty() {
        "No findings."
    } else {
        findings.trim()
    };
    println!("```\n{shown}\n```");
    Ok(0)
}
