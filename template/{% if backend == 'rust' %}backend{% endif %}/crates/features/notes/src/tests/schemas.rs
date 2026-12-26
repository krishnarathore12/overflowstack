use garde::Validate;
use serde_json::{Value, from_value, json};

use crate::schemas::NoteCreate;

fn is_accepted(payload: Value) -> bool {
    from_value::<NoteCreate>(payload).is_ok_and(|note| note.validate().is_ok())
}

#[test]
fn valid_titles_are_accepted() {
    for title in [
        "\u{FEFF}",
        "\u{180E}",
        "Buy milk",
        "x",
        "  padded  ",
        &"a".repeat(200),
        &"\u{1F600}".repeat(200),
    ] {
        assert!(is_accepted(json!({ "title": title })), "{title:?}");
    }
}

#[test]
fn invalid_payloads_are_rejected() {
    for payload in [
        json!({ "title": "" }),
        json!({ "title": "   " }),
        json!({ "title": "\t\n" }),
        json!({ "title": "\u{85}" }),
        json!({ "title": "\u{A0}\u{3000}" }),
        json!({ "title": "a".repeat(201) }),
        json!({ "title": "nul\0inside" }),
        json!({ "title": 123 }),
        json!({ "title": null }),
        json!({}),
        json!({ "title": "ok", "colour": "red" }),
    ] {
        assert!(!is_accepted(payload.clone()), "{payload}");
    }
}
