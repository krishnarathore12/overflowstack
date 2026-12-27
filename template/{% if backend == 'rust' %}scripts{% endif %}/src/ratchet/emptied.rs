use std::collections::BTreeMap;

use regex::{Regex, RegexBuilder};

struct Language {
    start: &'static str,
    name: &'static str,
    helper: &'static str,
    check: &'static str,
    meaningless: &'static str,
    close: &'static str,
}

const RUST: Language = Language {
    start: r"^([ \t]*)#\[\s*(?:\w+::)*test\b[^\n]*",
    name: r"\bfn\s+(\w+)",
    helper: r"^[ \t]*(?:pub(?:\([^)]*\))? )?(?:async )?fn (\w+)",
    check: r"\b(?:debug_|prop_)?assert\w*!|\bshould_panic\b|\.(?:unwrap_err|expect_err)\(|\b(?:assert|expect|check|verify|validate)_\w+\(|\bpanic!",
    meaningless: r#"\b(?:debug_|prop_)?assert!\s*\(\s*true\b|assert_eq!\s*\(\s*(?:true,\s*true|false,\s*false|1,\s*1)\s*\)"#,
    close: r"\}$",
};
const TYPESCRIPT: Language = Language {
    start: r"^([ \t]*)(?:it|test)(?:\.(?:each|for|concurrent|sequential|only))?\s*\(",
    name: r#"['"`]([^'"`\n]+)['"`]"#,
    helper: r"^(?:async )?function (\w+)|^const (\w+) = (?:async )?\(",
    check: r"\b(?:expect(?:\.(?:soft|poll)|[A-Z]\w*)?|(?:assert|check|verify|validate)(?:[A-Z]\w*)?)\s*\(",
    meaningless: r#"\bexpect(?:\.soft)?\s*\(\s*(?:true|false|null|undefined|\d+|'[^'\n]*'|"[^"\n]*")\s*\)"#,
    close: r"(?:\}(?:, \w+)?)?\)$",
};

type Counts = BTreeMap<String, usize>;

fn lines(text: &str) -> Result<Regex, regex::Error> {
    RegexBuilder::new(text).multi_line(true).build()
}

fn body_end(
    source: &str,
    from: usize,
    limit: usize,
    indent: &str,
    close: &str,
) -> Result<usize, regex::Error> {
    let rest = &source[from..limit];
    let first_line = rest.lines().next().unwrap_or_default();
    if first_line.ends_with(')') {
        return Ok(from + first_line.len());
    }
    let closing = lines(&format!("^{indent}{close}"))?;
    Ok(closing.find(rest).map_or(limit, |found| from + found.end()))
}

fn checks_per_test(language: &Language, source: &str) -> Result<Counts, regex::Error> {
    let (start, name, check) = (
        lines(language.start)?,
        lines(language.name)?,
        lines(language.check)?,
    );
    let (helper, meaningless) = (lines(language.helper)?, lines(language.meaningless)?);
    let mut bodies = Vec::new();
    let starts: Vec<_> = start.captures_iter(source).collect();
    for (position, found) in starts.iter().enumerate() {
        let from = found.get(0).map_or(0, |whole| whole.end());
        let next = starts.get(position + 1).and_then(|next| next.get(0));
        let limit = next.map_or(source.len(), |next| next.start());
        bodies.push((
            from,
            body_end(source, from, limit, &found[1], language.close)?,
        ));
    }
    let mut helpers = Vec::new();
    for found in helper.captures_iter(source) {
        let Some(whole) = found.get(0) else { continue };
        let inside_a_test = bodies
            .iter()
            .any(|(from, to)| (*from..*to).contains(&whole.end()));
        let indent: String = whole
            .as_str()
            .chars()
            .take_while(|letter| *letter == ' ')
            .collect();
        let end = body_end(source, whole.end(), source.len(), &indent, r"\}")?;
        if !inside_a_test && check.is_match(&source[whole.end()..end]) {
            let called = found
                .get(1)
                .or_else(|| found.get(2))
                .map_or("", |name| name.as_str());
            helpers.push(lines(&format!(r"\b{called}\("))?);
        }
    }
    let mut counts = Counts::new();
    for (from, to) in bodies {
        let body = &source[from..to];
        let Some(name) = name.captures(body) else {
            continue;
        };
        let direct = check
            .find_iter(body)
            .count()
            .saturating_sub(meaningless.find_iter(body).count());
        let through_helpers: usize = helpers
            .iter()
            .map(|helper| {
                helper
                    .find_iter(body)
                    .filter(|call| !check.is_match(call.as_str()))
                    .count()
            })
            .sum();
        *counts.entry(name[1].to_owned()).or_default() += direct + through_helpers;
    }
    Ok(counts)
}

pub struct Compared {
    pub empty: Vec<String>,
    pub fewer: Vec<String>,
}

pub fn compare(path: &str, old: &str, new: &str) -> Result<Compared, regex::Error> {
    let language = if path.ends_with(".rs") {
        &RUST
    } else {
        &TYPESCRIPT
    };
    let (old, new) = (
        checks_per_test(language, old)?,
        checks_per_test(language, new)?,
    );
    let empty = new
        .iter()
        .filter(|(name, checks)| **checks == 0 && old.get(*name) != Some(&0))
        .map(|(name, _)| format!("{path}: {name}"))
        .collect();
    let fewer = new
        .iter()
        .filter_map(|(name, checks)| Some((name, checks, old.get(name)?)))
        .filter(|(_, checks, before)| **checks > 0 && checks < before)
        .map(|(name, checks, before)| format!("{path}: {name} ({before} -> {checks})"))
        .collect();
    Ok(Compared { empty, fewer })
}

#[cfg(test)]
mod tests {
    use super::compare;

    const RUST: &str = "fn listed(list: &[u8]) {\n    assert!(list.is_empty());\n}\n\n#[test]\nfn adds() {\n    assert_eq!(add(1, 1), 2);\n    assert!(ready());\n}\n\n#[tokio::test]\nasync fn lists() {\n    listed(&all().await);\n}\n";
    const TYPESCRIPT: &str = "test('adds', () => {\n  expect(add(1, 1)).toBe(2)\n})\n\ntest('looks right', async ({\n  page,\n}) => {\n  await expectCleanDesign(page)\n})\n";

    fn empty(path: &str, old: &str, new: &str) -> Option<Vec<String>> {
        compare(path, old, new).ok().map(|found| found.empty)
    }

    #[test]
    fn an_unchanged_file_is_fine() {
        assert_eq!(empty("a.rs", RUST, RUST), Some(vec![]));
        assert_eq!(empty("a.test.ts", TYPESCRIPT, TYPESCRIPT), Some(vec![]));
        assert_eq!(empty("a.rs", "", RUST), Some(vec![]));
        assert_eq!(empty("a.test.ts", "", TYPESCRIPT), Some(vec![]));
    }

    #[test]
    fn a_test_that_lost_its_checks_is_found() {
        let hollow = RUST.replace("    listed(&all().await);\n", "    assert!(true);\n");
        assert_eq!(
            empty("a.rs", RUST, &hollow),
            Some(vec!["a.rs: lists".to_owned()])
        );
        let hollow = TYPESCRIPT.replace("expect(add(1, 1)).toBe(2)", "expect(true).toBe(true)");
        assert_eq!(
            empty("a.test.ts", TYPESCRIPT, &hollow),
            Some(vec!["a.test.ts: adds".to_owned()])
        );
    }

    #[test]
    fn a_test_that_checks_less_is_listed() {
        let weaker = RUST.replace("    assert!(ready());\n", "");
        let found = compare("a.rs", RUST, &weaker).map(|found| found.fewer);
        assert_eq!(found, Ok(vec!["a.rs: adds (2 -> 1)".to_owned()]));
    }
}
