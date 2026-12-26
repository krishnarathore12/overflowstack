use axum::Json;
use axum::extract::State;
use axum::http::StatusCode;
use shared::db::AppState;
use shared::errors::{ApiResult, InvalidBody, InvalidQuery};
use shared::extract::{Body, Params};
use utoipa_axum::router::OpenApiRouter;
use utoipa_axum::routes;

use crate::schemas::{NoteCreate, NotePage, NoteRead, NoteSearch};
use crate::service;

pub fn router() -> OpenApiRouter<AppState> {
    OpenApiRouter::new().routes(routes!(list_notes, create_note))
}

/// List notes, newest first, optionally only those whose title contains `q`.
#[utoipa::path(
    get,
    path = "/notes",
    tag = "notes",
    params(NoteSearch),
    responses((status = 200, description = "Successful Response", body = NotePage), InvalidQuery)
)]
async fn list_notes(
    State(state): State<AppState>,
    Params(search): Params<NoteSearch>,
) -> ApiResult<Json<NotePage>> {
    Ok(Json(service::list_notes(&state.pool, &search).await?))
}

/// Create a note.
#[utoipa::path(
    post,
    path = "/notes",
    tag = "notes",
    request_body = NoteCreate,
    responses((status = 201, description = "Successful Response", body = NoteRead), InvalidBody)
)]
async fn create_note(
    State(state): State<AppState>,
    Body(data): Body<NoteCreate>,
) -> ApiResult<(StatusCode, Json<NoteRead>)> {
    let note = service::create_note(&state.pool, &data).await?;
    Ok((StatusCode::CREATED, Json(note)))
}
