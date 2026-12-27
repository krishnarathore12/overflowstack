use crate::project::{Outcome, files_under, frontend, shown};

const NAMES: &[&str] = &["sample.ts", "sample.tsx"];

pub fn check() -> Outcome {
    let files = files_under(&frontend().join("src"));
    let left: Vec<_> = files
        .iter()
        .filter(|path| NAMES.iter().any(|name| path.ends_with(name)))
        .collect();
    for path in &left {
        println!(
            "{} still feeds made-up data to a screen. Use api.ts in hooks.ts instead, then delete it.",
            shown(path)
        );
    }
    Ok(u8::from(!left.is_empty()))
}
