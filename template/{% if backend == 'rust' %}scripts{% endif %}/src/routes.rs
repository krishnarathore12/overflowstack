use std::collections::{BTreeMap, BTreeSet};
use std::env::temp_dir;
use std::fs;
use std::io;
use std::path::{Path, PathBuf};
use std::process::id;

use crate::project::{Outcome, all_output, command, files_under, frontend};

const ROUTES: &str = "src/routes";
const TREE: &str = "src/routeTree.gen.ts";

fn contents(folder: &Path) -> BTreeMap<PathBuf, String> {
    let mut files = files_under(&folder.join(ROUTES));
    files.push(folder.join(TREE));
    files
        .iter()
        .filter_map(|path| {
            Some((
                path.strip_prefix(folder).ok()?.to_owned(),
                fs::read_to_string(path).ok()?,
            ))
        })
        .collect()
}

fn regenerated(scratch: &Path) -> io::Result<Result<BTreeMap<PathBuf, String>, String>> {
    for (path, text) in contents(&frontend()) {
        let target = scratch.join(path);
        fs::create_dir_all(target.parent().unwrap_or(scratch))?;
        fs::write(target, text)?;
    }
    let generator = frontend().join("node_modules/.bin/tsr");
    let done = command(&[&*generator.to_string_lossy(), "generate"], scratch).output()?;
    if done.status.success() {
        return Ok(Ok(contents(scratch)));
    }
    Ok(Err(format!(
        "Could not generate the route tree:\n{}",
        all_output(&done)
    )))
}

pub fn check() -> Outcome {
    if !frontend().join(ROUTES).is_dir() {
        println!("No frontend/src/routes folder, so there is no route tree to check.");
        return Ok(0);
    }
    let scratch = temp_dir().join(format!("overflowstack-routes-{}", id()));
    let made = regenerated(&scratch);
    let _ = fs::remove_dir_all(&scratch);
    let fresh = made??;
    let current = contents(&frontend());
    let names: BTreeSet<_> = fresh.keys().chain(current.keys()).collect();
    let stale: Vec<_> = names
        .into_iter()
        .filter(|name| fresh.get(*name) != current.get(*name))
        .collect();
    for path in &stale {
        println!("out of date: frontend/{}", path.display());
    }
    if stale.is_empty() {
        println!("The route tree is up to date");
        return Ok(0);
    }
    println!("The route tree does not match the files in frontend/src/routes. Run `make routes`.");
    Ok(1)
}
