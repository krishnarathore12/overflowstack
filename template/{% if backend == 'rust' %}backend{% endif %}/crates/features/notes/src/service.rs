use shared::errors::ApiResult;
use shared::pages::{pages_for, window};
use sqlx::PgPool;

use crate::schemas::{NoteCreate, NotePage, NoteRead, NoteSearch};

pub(crate) async fn list_notes(pool: &PgPool, search: &NoteSearch) -> ApiResult<NotePage> {
    let total = sqlx::query_scalar!(
        r#"SELECT count(*) AS "total!" FROM notes WHERE strpos(lower(title), lower($1)) > 0"#,
        search.q,
    )
    .fetch_one(pool)
    .await?;
    let shown = window(search.page)?;
    let items = sqlx::query_as!(
        NoteRead,
        "SELECT id, title, created_at FROM notes WHERE strpos(lower(title), lower($1)) > 0
        ORDER BY created_at DESC, id DESC LIMIT $2 OFFSET $3",
        search.q,
        shown.limit,
        shown.offset,
    )
    .fetch_all(pool)
    .await?;
    Ok(NotePage {
        items,
        pages: pages_for(total),
    })
}

pub(crate) async fn create_note(pool: &PgPool, data: &NoteCreate) -> ApiResult<NoteRead> {
    let note = sqlx::query_as!(
        NoteRead,
        "INSERT INTO notes (title) VALUES ($1) RETURNING id, title, created_at",
        data.title,
    )
    .fetch_one(pool)
    .await?;
    Ok(note)
}
