use std::collections::BTreeMap;
use std::env;
use std::error::Error;
use std::fs;
use std::os::unix::fs::symlink;
use std::path::{Path, PathBuf};
use std::process::Command;

use regex::Regex;
use serde_json::{Value, json};
use sha2::{Digest, Sha256};

use crate::project::{
    Outcome, all_output, backend, backend_copy, command, exit_code, files_under, shown,
};

const TRUSTED_AXIOMS: &[&str] = &["propext", "Classical.choice", "Quot.sound"];
const CLAIMS: &str = "Rules/acceptance";
const VERIFICATION: &str = "Rules/Verification";
const EXTRACTION: &str = "Rules/Extraction";
const LIBRARIES: &str = ".lake/libraries.json";
const COPIED: &[&str] = &["Cargo.toml", "Cargo.lock", "hax.toml", "crates"];

pub fn are_used() -> bool {
    backend().join("hax.toml").is_file()
}

fn folder() -> PathBuf {
    backend().join("crates/rules/proofs")
}

fn lake(words: &[&str]) -> Command {
    let mut lake = command(&[&["lake"], words].concat(), &folder());
    let home = env::var("HOME").unwrap_or_default();
    let path = env::var("PATH").unwrap_or_default();
    lake.env("PATH", format!("{home}/.elan/bin:{path}"))
        .env("MATHLIB_NO_CACHE_ON_UPDATE", "1");
    lake
}

fn lake_with_ready_libraries(words: &[&str]) -> Command {
    lake(&[&["--packages", LIBRARIES], words].concat())
}

fn library_folders(manifest: &str) -> Result<Value, Box<dyn Error>> {
    let mut manifest: Value = serde_json::from_str(manifest)?;
    let packages = manifest["packages"].as_array_mut();
    for package in packages.ok_or("lake-manifest.json lists no packages")? {
        let name = package["name"].as_str().unwrap_or_default();
        let inside = package["subDir"].as_str().unwrap_or_default();
        let folder = Path::new(".lake/packages").join(name).join(inside);
        package["dir"] = json!(folder);
        package["type"] = json!("path");
    }
    Ok(json!({ "version": manifest["version"], "packages": manifest["packages"] }))
}

fn shared_packages() -> Result<PathBuf, Box<dyn Error>> {
    let mut key = Sha256::new();
    for name in ["lake-manifest.json", "lean-toolchain"] {
        key.update(fs::read(folder().join(name))?);
    }
    let digest: String = key
        .finalize()
        .iter()
        .take(6)
        .map(|byte| format!("{byte:02x}"))
        .collect();
    let cache = env::var("XDG_CACHE_HOME")
        .or_else(|_| env::var("HOME").map(|home| format!("{home}/.cache")))?;
    Ok(Path::new(&cache).join(format!("overflowstack/lean-{digest}")))
}

fn link_packages() -> Result<PathBuf, Box<dyn Error>> {
    let (shared, link) = (shared_packages()?, folder().join(".lake/packages"));
    fs::create_dir_all(&shared)?;
    fs::create_dir_all(folder().join(".lake"))?;
    if fs::read_link(&link).ok().as_ref() != Some(&shared) {
        if fs::symlink_metadata(&link).is_ok_and(|found| found.is_symlink()) {
            fs::remove_file(&link)?;
        }
        symlink(&shared, &link)?;
    }
    let manifest = fs::read_to_string(folder().join("lake-manifest.json"))?;
    fs::write(
        folder().join(LIBRARIES),
        library_folders(&manifest)?.to_string(),
    )?;
    Ok(shared)
}

fn mathlib_modules(packages: &Path) -> Result<Vec<String>, Box<dyn Error>> {
    let import = Regex::new(r"(?m)^(?:public |meta )*import (Mathlib[\w.]*)")?;
    let mut modules = Vec::new();
    for package in ["aeneas/backends/lean", "hax"] {
        for path in files_under(&packages.join(package)) {
            let text = fs::read_to_string(path).unwrap_or_default();
            modules.extend(import.captures_iter(&text).map(|found| found[1].to_owned()));
        }
    }
    modules.sort();
    modules.dedup();
    Ok(modules)
}

fn must(mut step: Command, task: &str) -> Result<(), Box<dyn Error>> {
    match step.status() {
        Ok(status) if status.success() => Ok(()),
        Ok(_) => Err(format!("Could not {task}.").into()),
        Err(problem) => Err(format!("Could not {task} ({problem}). Run `make setup`.").into()),
    }
}

fn prepare() -> Outcome {
    let packages = link_packages()?;
    let ready = packages.join("ready");
    if !ready.exists() {
        println!(
            "Fetching the Lean libraries once for every project, into {}",
            packages.display()
        );
        must(lake(&["env", "true"]), "fetch the Lean libraries")?;
        let modules = mathlib_modules(&packages)?;
        let names: Vec<&str> = modules.iter().map(String::as_str).collect();
        must(
            lake(&[&["exe", "cache", "get"], names.as_slice()].concat()),
            "fetch the built parts of Mathlib",
        )?;
        must(
            lake(&["build", "Hax", "CoreModels"]),
            "build the Lean libraries",
        )?;
        fs::write(ready, "")?;
    }
    println!("The Lean libraries are ready.");
    Ok(0)
}

fn translation(proofs: &Path) -> BTreeMap<String, String> {
    let folder = proofs.join(EXTRACTION);
    let read = |path: PathBuf| {
        let name = path.strip_prefix(&folder).ok()?.display().to_string();
        Some((name, fs::read_to_string(&path).ok()?))
    };
    files_under(&folder).into_iter().filter_map(read).collect()
}

fn fresh_translation() -> Result<BTreeMap<String, String>, Box<dyn Error>> {
    let copy = backend_copy("lean-translation", COPIED)?;
    let done = command(&["cargo", "hax", "extract"], &copy)
        .env(
            "CARGO_TARGET_DIR",
            backend().join("target/lean-translation-build"),
        )
        .output()?;
    if !done.status.success() {
        return Err(format!(
            "Hax could not translate crates/rules to Lean. Keep the rule to plain numbers, structs and enums, \
            or stop and tell the user.\n{}",
            all_output(&done)
        )
        .into());
    }
    Ok(translation(&copy.join("crates/rules/proofs")))
}

fn translate(only_check: bool) -> Outcome {
    let (fresh, saved) = (fresh_translation()?, translation(&folder()));
    if fresh == saved {
        println!("The Lean translation of crates/rules is up to date.");
        return Ok(0);
    }
    if only_check {
        println!("The Lean translation does not match crates/rules. Run `make proofs`.");
        return Ok(1);
    }
    let target = folder().join(EXTRACTION);
    let _ = fs::remove_dir_all(&target);
    fs::create_dir_all(&target)?;
    for (name, text) in fresh {
        fs::write(target.join(name), text)?;
    }
    println!("Wrote the new Lean translation to {}", shown(&target));
    Ok(0)
}

fn module_name(path: &Path) -> Option<String> {
    let name = path.strip_prefix(folder()).ok()?.with_extension("");
    let parts: Vec<_> = name.iter().map(|part| part.to_string_lossy()).collect();
    (path.extension()? == "lean").then(|| parts.join("."))
}

fn proof_modules() -> Vec<String> {
    let files = files_under(&folder().join(VERIFICATION));
    files.iter().filter_map(|path| module_name(path)).collect()
}

struct Claims {
    modules: Vec<String>,
    names: Vec<String>,
}

fn claims() -> Result<Claims, Box<dyn Error>> {
    let theorem = Regex::new(r"(?m)^theorem\s+([\w.']+)")?;
    let mut claims = Claims {
        modules: Vec::new(),
        names: Vec::new(),
    };
    for path in files_under(&folder().join(CLAIMS)) {
        let text = fs::read_to_string(&path)?;
        claims.modules.extend(module_name(&path));
        claims.names.extend(
            theorem
                .captures_iter(&text)
                .map(|found| format!("Claims.{}", &found[1])),
        );
    }
    if claims.names.is_empty() {
        return Err(format!("There are no claims in {}.", shown(&folder().join(CLAIMS))).into());
    }
    Ok(claims)
}

fn untrusted(listing: &str) -> Result<Vec<String>, Box<dyn Error>> {
    let entry = Regex::new(r"(?s)'([^']+)' depends on axioms: \[(.*?)\]")?;
    let mut findings = Vec::new();
    for found in entry.captures_iter(listing) {
        for axiom in found[2]
            .split(',')
            .map(str::trim)
            .filter(|axiom| !TRUSTED_AXIOMS.contains(axiom))
        {
            let reason = if axiom == "sorryAx" {
                "a proof that is not finished (`sorry`)"
            } else {
                axiom
            };
            findings.push(format!("{} relies on {reason}", &found[1]));
        }
    }
    Ok(findings)
}

fn check() -> Outcome {
    link_packages()?;
    let Claims { modules, names } = claims()?;
    let proofs = proof_modules();
    let words: Vec<&str> = ["build", "--quiet"]
        .into_iter()
        .chain(modules.iter().chain(&proofs).map(String::as_str))
        .collect();
    let built = lake_with_ready_libraries(&words)
        .output()
        .map_err(|problem| format!("Could not run lake ({problem}). Run `make setup`."))?;
    if !built.status.success() {
        println!("{}", all_output(&built));
        return Ok(exit_code(built.status));
    }
    let imports: String = modules
        .iter()
        .map(|module| format!("import {module}\n"))
        .collect();
    let questions: String = names
        .iter()
        .map(|name| format!("#print axioms {name}\n"))
        .collect();
    let audit = folder().join(".lake/audit.lean");
    fs::write(&audit, imports + &questions)?;
    let listed =
        lake_with_ready_libraries(&["env", "lean", &audit.display().to_string()]).output()?;
    let listing = all_output(&listed);
    let answered = names
        .iter()
        .filter(|name| listing.contains(&format!("'{name}' ")))
        .count();
    if !listed.status.success() || answered != names.len() {
        return Err(format!("Could not list what the claims rely on:\n{listing}").into());
    }
    let findings = untrusted(&listing)?;
    for finding in &findings {
        println!("{finding}");
    }
    if findings.is_empty() {
        println!(
            "{} claims are proved for the Lean translation of crates/rules.",
            names.len()
        );
    }
    Ok(u8::from(!findings.is_empty()))
}

pub fn manage(words: &[&str]) -> Outcome {
    match words {
        ["prepare"] => prepare(),
        ["translate"] => translate(false),
        ["translate", "--check"] => translate(true),
        ["check"] => check(),
        _ => Err("Use: proofs prepare, translate, translate --check, or check".into()),
    }
}

#[cfg(test)]
mod tests {
    use super::{library_folders, untrusted};

    #[test]
    fn libraries_are_used_as_plain_folders() {
        let manifest = r#"{"version": "1", "packages": [{"name": "a", "type": "git", "subDir": "b/c"}, {"name": "d", "type": "git", "subDir": null}]}"#;
        let found = library_folders(manifest).unwrap_or_default();
        assert_eq!(found["packages"][0]["dir"], ".lake/packages/a/b/c");
        assert_eq!(found["packages"][0]["type"], "path");
        assert_eq!(found["packages"][1]["dir"], ".lake/packages/d/");
    }

    #[test]
    fn only_the_three_standard_axioms_are_trusted() {
        let listing = "'Claims.a' depends on axioms: [propext, Quot.sound]\n\
            'Claims.b' depends on axioms: [propext,\n sorryAx]\n'Claims.c' does not depend on any axioms\n";
        let found = untrusted(listing).unwrap_or_default();
        assert_eq!(
            found,
            ["Claims.b relies on a proof that is not finished (`sorry`)"]
        );
    }
}
