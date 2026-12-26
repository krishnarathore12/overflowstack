use shared::db::AppState;
use utoipa_axum::router::OpenApiRouter;

pub(crate) fn features() -> OpenApiRouter<AppState> {
    OpenApiRouter::new().merge(notes::router())
}
