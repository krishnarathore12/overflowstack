mod health;
mod registry;

#[cfg(test)]
mod tests;

use std::any::Any;

use axum::http::StatusCode;
use axum::response::Response;
use axum::routing::get;
use axum::{Json, Router, middleware};
use shared::db::AppState;
use shared::errors::{ErrorDetail, ValidationErrors, ValidationProblem, crashed, plain};
use shared::request_log::log_request;
use tower_http::catch_panic::CatchPanicLayer;
use utoipa::OpenApi;
use utoipa::openapi::{InfoBuilder, OpenApi as Document};
use utoipa_axum::router::OpenApiRouter;
use utoipa_axum::routes;

#[derive(OpenApi)]
#[openapi(components(schemas(ErrorDetail, ValidationErrors, ValidationProblem)))]
struct Described;

fn routes() -> (Router<AppState>, Document) {
    let api = OpenApiRouter::new()
        .routes(routes!(health::health))
        .merge(registry::features());
    let mut document = Described::openapi();
    document.info = InfoBuilder::new().title("API").version("0.1.0").build();
    OpenApiRouter::with_openapi(document)
        .nest("/api", api)
        .split_for_parts()
}

pub fn openapi() -> Document {
    routes().1
}

async fn not_found() -> Response {
    plain(StatusCode::NOT_FOUND, "Not Found")
}

async fn method_not_allowed() -> Response {
    plain(StatusCode::METHOD_NOT_ALLOWED, "Method Not Allowed")
}

fn panicked(_: Box<dyn Any + Send>) -> Response {
    crashed()
}

fn assemble(router: Router<AppState>, state: AppState) -> Router {
    router
        .fallback(not_found)
        .method_not_allowed_fallback(method_not_allowed)
        .layer(CatchPanicLayer::custom(panicked))
        .layer(middleware::from_fn(log_request))
        .with_state(state)
}

pub fn app(state: AppState) -> Router {
    let (router, document) = routes();
    let described = router.route("/api/openapi.json", get(async move || Json(document)));
    assemble(described, state)
}
