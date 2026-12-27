mod names;

use std::error::Error;
use std::fs;
use std::path::{Path, PathBuf};
use std::process::Command;

use crate::design::{self, BUILD_IT_FIRST, NOT_APPROVED};
use crate::project::{Outcome, backend, command, files_under, frontend, option, root, shown};
use names::Names;

const SAMPLE: &str = "notes";
const SOURCES: &[&str] = &[
    "backend/crates/features/notes",
    "frontend/src/features/notes",
    "frontend/src/routes/notes.tsx",
    "frontend/e2e/notes.spec.ts",
];
const SAMPLE_MIGRATION: &str = "_create_notes.";

fn sample_files(source: &Path) -> Vec<PathBuf> {
    if source.is_file() {
        vec![source.to_owned()]
    } else {
        files_under(source)
    }
}

fn write_copy(names: &Names, path: &Path, target: &Path) -> Result<PathBuf, Box<dyn Error>> {
    fs::create_dir_all(target.parent().unwrap_or(target))?;
    let typescript = path
        .extension()
        .is_some_and(|extension| extension == "ts" || extension == "tsx");
    fs::write(
        target,
        names.rename(&fs::read_to_string(path)?, typescript)?,
    )?;
    println!("  created {}", shown(target));
    Ok(target.to_owned())
}

fn copy_migration(names: &Names) -> Result<(), Box<dyn Error>> {
    let clock = Command::new("date")
        .args(["-u", "+%Y%m%d%H%M%S"])
        .output()?;
    let stamp = String::from_utf8(clock.stdout)?;
    for path in files_under(&backend().join("migrations")) {
        let name = path
            .file_name()
            .unwrap_or_default()
            .to_string_lossy()
            .into_owned();
        if let Some((_, rest)) = name.split_once(SAMPLE_MIGRATION) {
            let renamed = names.rename(&format!("{SAMPLE_MIGRATION}{rest}"), false)?;
            write_copy(
                names,
                &path,
                &path.with_file_name(format!("{}{renamed}", stamp.trim())),
            )?;
        }
    }
    Ok(())
}

fn add_after(path: &Path, line: &str, new: &str) -> Result<(), Box<dyn Error>> {
    let text = fs::read_to_string(path)?;
    let position = text
        .find(line)
        .ok_or_else(|| format!("{} does not mention the sample", shown(path)))?;
    let at = position + line.len();
    fs::write(path, format!("{}{new}{}", &text[..at], &text[at..]))?;
    Ok(())
}

fn register(plural: &str) -> Result<(), Box<dyn Error>> {
    add_after(
        &backend().join("Cargo.toml"),
        "notes = { path = \"crates/features/notes\" }\n",
        &format!("{plural} = {{ path = \"crates/features/{plural}\" }}\n"),
    )?;
    add_after(
        &backend().join("crates/api/Cargo.toml"),
        "notes.workspace = true\n",
        &format!("{plural}.workspace = true\n"),
    )?;
    add_after(
        &backend().join("crates/api/src/registry.rs"),
        ".merge(notes::router())",
        &format!(".merge({plural}::router())"),
    )
}

fn tidy(written: &[PathBuf]) -> bool {
    let mut ready = true;
    let screens: Vec<String> = written
        .iter()
        .filter(|path| path.starts_with(frontend()))
        .map(|path| path.display().to_string())
        .collect();
    let steps: [(&str, Vec<&str>, PathBuf); 4] = [
        (
            "format the backend; run `make format`",
            vec!["cargo", "fmt"],
            backend(),
        ),
        (
            "add the package to Cargo.lock; run `make relock`",
            vec!["cargo", "update", "--quiet", "--workspace", "--offline"],
            backend(),
        ),
        (
            "format the frontend; run `make format`",
            [
                vec!["pnpm", "exec", "prettier", "--write", "--log-level=silent"],
                screens.iter().map(String::as_str).collect(),
            ]
            .concat(),
            frontend(),
        ),
        (
            "regenerate the route tree; run `make routes`",
            vec!["pnpm", "--silent", "routes"],
            frontend(),
        ),
    ];
    for (task, words, folder) in steps {
        if !command(&words, &folder)
            .status()
            .is_ok_and(|status| status.success())
        {
            println!("Could not {task}.");
            ready = false;
        }
    }
    ready
}

pub fn create(words: &[&str]) -> Outcome {
    match design::state() {
        Err(problem) => {
            println!("{problem}");
            return Ok(1);
        }
        Ok(Some(value)) if value == NOT_APPROVED => {
            println!(
                "No new features yet: the design system is not approved (app.json has \"design\": \"none\"). {BUILD_IT_FIRST}"
            );
            return Ok(1);
        }
        Ok(_) => {}
    }
    let plural = words.first().copied().unwrap_or_default().trim();
    let singular = option(words, "--singular").unwrap_or_default().trim();
    let names = match Names::choose(plural, singular) {
        Ok(names) => names,
        Err(problem) => {
            println!("{problem}");
            return Ok(2);
        }
    };
    let plural = names.plural.snake();
    let targets = SOURCES
        .iter()
        .map(|source| {
            Ok((
                root().join(source),
                root().join(names.rename(source, false)?),
            ))
        })
        .collect::<Result<Vec<(PathBuf, PathBuf)>, regex::Error>>()?;
    let taken: Vec<String> = targets
        .iter()
        .filter(|(_, target)| !sample_files(target).is_empty())
        .map(|(_, target)| shown(target))
        .collect();
    if !taken.is_empty() {
        println!("Already exists: {}", taken.join(", "));
        return Ok(1);
    }
    let gone: Vec<String> = targets
        .iter()
        .filter(|(source, _)| !source.exists())
        .map(|(source, _)| shown(source))
        .collect();
    if !gone.is_empty() {
        println!(
            "The sample feature is gone ({}); copy an existing feature by hand.",
            gone.join(", ")
        );
        return Ok(1);
    }
    let mut written = Vec::new();
    for path in targets.iter().flat_map(|(source, _)| sample_files(source)) {
        let target = root().join(names.rename(&shown(&path), false)?);
        written.push(write_copy(&names, &path, &target)?);
    }
    copy_migration(&names)?;
    register(&plural)?;
    if !tidy(&written) {
        println!(
            "\nThe files for '{plural}' are there, but they are not ready. Fix the problems above first."
        );
        return Ok(1);
    }
    println!(
        "\nCreated feature '{plural}' from the '{SAMPLE}' sample. One of them is called '{}'. Next:\n  \
        1. make queries, then make api-types\n  \
        2. Link to /{} in the header, in frontend/src/routes/__root.tsx. The browser test fails until you do.\n  \
        3. Build the screen with made-up data and ask the user to approve it, as the build-feature skill says.\n  \
        4. Then edit the new migration in backend/migrations/, schemas.rs and service.rs to describe the real data.\n  \
        5. make queries, then make api-types\n  \
        6. make verify\n",
        names.singular.prose(),
        names.plural.kebab()
    );
    Ok(0)
}
