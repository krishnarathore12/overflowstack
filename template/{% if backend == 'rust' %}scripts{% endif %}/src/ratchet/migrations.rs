use std::error::Error;

use regex::RegexBuilder;

use super::{Changes, matches};
use crate::project::read;
use crate::ratchet::rules::MIGRATIONS;

const KEEPS_DATA: &[&str] = &[
    "constraint",
    "default",
    "expression",
    "function",
    "identity",
    "index",
    "not",
    "policy",
    "rule",
    "trigger",
    "view",
];

fn lines_that_delete_data(sql: &str) -> Result<Vec<usize>, regex::Error> {
    let insensitive = |text: &str| RegexBuilder::new(text).case_insensitive(true).build();
    let comments = insensitive(r"--[^\n]*")?;
    let sql = comments.replace_all(sql, "");
    let line_of = |at: usize| sql[..at].matches('\n').count() + 1;
    let deletes = insensitive(r"\b(truncate|delete\s+from)\b")?;
    let drops = insensitive(r#"\bdrop\s+"?(\w+)"#)?;
    let mut lines: Vec<usize> = deletes
        .find_iter(&sql)
        .map(|found| line_of(found.start()))
        .collect();
    for found in drops.captures_iter(&sql) {
        if !KEEPS_DATA.contains(&found[1].to_lowercase().as_str()) {
            lines.extend(found.get(0).map(|whole| line_of(whole.start())));
        }
    }
    lines.sort_unstable();
    lines.dedup();
    Ok(lines)
}

pub fn data_loss_findings(changes: &Changes) -> Result<Vec<String>, Box<dyn Error>> {
    let mut findings = Vec::new();
    for (path, status) in changes {
        if *status != 'A'
            || !matches(path, MIGRATIONS)
            || !path.ends_with(".sql")
            || path.ends_with(".down.sql")
        {
            continue;
        }
        let lines = lines_that_delete_data(&read(path))?;
        if !lines.is_empty() {
            let shown = lines
                .iter()
                .map(ToString::to_string)
                .collect::<Vec<_>>()
                .join(", ");
            findings.push(format!(
                "new migration deletes stored data: {path}, line {shown}. \
                If this is a rename, use ALTER TABLE ... RENAME. If the data should go, stop and ask the user"
            ));
        }
    }
    Ok(findings)
}

#[cfg(test)]
mod tests {
    use super::lines_that_delete_data;

    #[test]
    fn dropping_a_column_is_found_with_and_without_the_word_column() {
        let sql = "ALTER TABLE notes ADD name text;\nALTER TABLE notes DROP title;\nalter table notes drop column x;";
        assert_eq!(lines_that_delete_data(sql).ok(), Some(vec![2, 3]));
    }

    #[test]
    fn changes_that_keep_the_rows_are_fine() {
        let sql = "-- drop table notes\nALTER TABLE notes DROP CONSTRAINT x;\nALTER TABLE notes ALTER a DROP NOT NULL;\nDROP INDEX y;";
        assert_eq!(lines_that_delete_data(sql).ok(), Some(vec![]));
    }
}
