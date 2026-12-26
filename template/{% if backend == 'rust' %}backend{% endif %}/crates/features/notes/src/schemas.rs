use chrono::{DateTime, Utc};
use garde::Validate;
use serde::{Deserialize, Serialize};
use shared::pages::{LAST_PAGE_ALLOWED, first_page};
use utoipa::{IntoParams, ToSchema};

pub(crate) const TITLE_MAX_LENGTH: usize = 200;

fn has_no_nul(text: &str, (): &()) -> garde::Result {
    if text.contains('\0') {
        return Err(garde::Error::new("must not contain the NUL character"));
    }
    Ok(())
}

fn is_not_blank(text: &str, (): &()) -> garde::Result {
    if text.trim().is_empty() {
        return Err(garde::Error::new("must not be blank"));
    }
    Ok(())
}

/// The fields a client sends to create a note.
#[derive(Debug, Deserialize, Validate, ToSchema)]
#[serde(deny_unknown_fields)]
pub(crate) struct NoteCreate {
    #[garde(length(chars, min = 1, max = TITLE_MAX_LENGTH), custom(is_not_blank), custom(has_no_nul))]
    #[schema(
        min_length = 1,
        max_length = 200,
        pattern = r"^[^\x00]*[^\s\x00][^\x00]*$"
    )]
    pub(crate) title: String,
}

#[derive(Debug, Deserialize, Validate, IntoParams)]
#[into_params(parameter_in = Query)]
pub(crate) struct NoteSearch {
    #[serde(default = "first_page")]
    #[garde(range(min = first_page(), max = LAST_PAGE_ALLOWED))]
    #[param(default = 1, minimum = 1, maximum = 10_000)]
    pub(crate) page: u64,
    #[serde(default)]
    #[garde(length(chars, max = TITLE_MAX_LENGTH), custom(has_no_nul))]
    #[param(default = "", max_length = 200, pattern = r"^[^\x00]*$")]
    pub(crate) q: String,
}

/// A stored note.
#[derive(Debug, Serialize, ToSchema)]
pub(crate) struct NoteRead {
    pub(crate) id: i32,
    pub(crate) title: String,
    pub(crate) created_at: DateTime<Utc>,
}

/// One page of notes, and how many pages there are.
#[derive(Debug, Serialize, ToSchema)]
pub(crate) struct NotePage {
    pub(crate) items: Vec<NoteRead>,
    pub(crate) pages: u64,
}
