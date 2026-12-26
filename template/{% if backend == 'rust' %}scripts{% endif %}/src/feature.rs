use std::error::Error;
use std::fs;
use std::path::{Path, PathBuf};
use std::process::Command;

use crate::design::{self, BUILD_IT_FIRST, NOT_APPROVED};
use crate::project::{Outcome, backend, command, files_under, frontend, option, root, shown};

const SAMPLE: (&str, &str) = ("notes", "note");
const SOURCES: &[&str] = &[
    "backend/crates/features/notes",
    "frontend/src/features/notes",
    "frontend/src/routes/notes.tsx",
    "frontend/e2e/notes.spec.ts",
];
const SAMPLE_MIGRATION: &str = "_create_notes.";

struct Names {
    pairs: [(String, String); 4],
}

fn capitalized(word: &str) -> String {
    let mut letters = word.chars();
    letters
        .next()
        .map(|first| first.to_uppercase().chain(letters).collect())
        .unwrap_or_default()
}

impl Names {
    fn new(plural: &str, singular: &str) -> Self {
        let pair = |old: &str, new: &str| (old.to_owned(), new.to_owned());
        Self {
            pairs: [
                pair(&capitalized(SAMPLE.0), &capitalized(plural)),
                pair(SAMPLE.0, plural),
                pair(&capitalized(SAMPLE.1), &capitalized(singular)),
                pair(SAMPLE.1, singular),
            ],
        }
    }

    fn rename(&self, text: &str) -> String {
        let slot = |index: usize| format!("\u{0}{index}\u{0}");
        let marked = self
            .pairs
            .iter()
            .enumerate()
            .fold(text.to_owned(), |text, (index, (old, _))| {
                text.replace(old, &slot(index))
            });
        self.pairs
            .iter()
            .enumerate()
            .fold(marked, |text, (index, (_, new))| {
                text.replace(&slot(index), new)
            })
    }
}

fn sample_files(source: &Path) -> Vec<PathBuf> {
    if source.is_file() {
        vec![source.to_owned()]
    } else {
        files_under(source)
    }
}

fn write_copy(names: &Names, path: &Path, target: &Path) -> Result<PathBuf, Box<dyn Error>> {
    fs::create_dir_all(target.parent().unwrap_or(target))?;
    fs::write(target, names.rename(&fs::read_to_string(path)?))?;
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
            let renamed = names.rename(&format!("{SAMPLE_MIGRATION}{rest}"));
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

fn tidy(written: &[PathBuf]) {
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
        }
    }
}

fn is_word(text: &str, shortest: usize) -> bool {
    (shortest..=40).contains(&text.len()) && text.bytes().all(|byte| byte.is_ascii_lowercase())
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
    let given = option(words, "--singular").unwrap_or_default().trim();
    let singular = if given.is_empty() {
        plural.strip_suffix('s').unwrap_or(plural)
    } else {
        given
    };
    if !is_word(plural, 3) || !is_word(singular, 2) {
        println!(
            "Give a plural lowercase name made of letters, for example: make feature name=invoices"
        );
        return Ok(2);
    }
    if plural == singular {
        println!("'{plural}' needs a singular form: make feature name={plural} singular=...");
        return Ok(2);
    }
    let names = Names::new(plural, singular);
    let targets: Vec<(PathBuf, PathBuf)> = SOURCES
        .iter()
        .map(|source| (root().join(source), root().join(names.rename(source))))
        .collect();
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
        let target = root().join(names.rename(&shown(&path)));
        written.push(write_copy(&names, &path, &target)?);
    }
    copy_migration(&names)?;
    register(plural)?;
    tidy(&written);
    println!(
        "\nCreated feature '{plural}' from the '{}' sample. Next:\n  \
        1. Edit the new migration in backend/migrations/, then schemas.rs and service.rs, to describe the real data.\n  \
        2. make queries\n  \
        3. make api-types\n  \
        4. Link to /{plural} in the header, in frontend/src/routes/__root.tsx. The browser test fails until you do.\n  \
        5. make verify\n",
        SAMPLE.0
    );
    Ok(0)
}
