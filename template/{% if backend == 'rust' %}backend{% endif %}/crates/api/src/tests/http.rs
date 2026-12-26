use axum::Router;
use axum::body::{Body, to_bytes};
use axum::http::{Method, Request, StatusCode};
use serde_json::{Value, json};
use shared::db::AppState;
use tower::ServiceExt;

pub(super) fn offline_state() -> AppState {
    AppState::connect("postgres://nobody@127.0.0.1:1/none").unwrap()
}

pub(super) async fn body(response: axum::response::Response) -> Value {
    let bytes = to_bytes(response.into_body(), usize::MAX).await.unwrap();
    serde_json::from_slice(&bytes).unwrap()
}

pub(super) async fn send(app: Router, method: Method, path: &str) -> axum::response::Response {
    let request = Request::builder()
        .method(method)
        .uri(path)
        .body(Body::empty());
    app.oneshot(request.unwrap()).await.unwrap()
}

#[tokio::test]
async fn health_reports_ok() {
    let response = send(crate::app(offline_state()), Method::GET, "/api/health").await;

    assert_eq!(response.status(), StatusCode::OK);
    assert_eq!(body(response).await, json!({ "status": "ok" }));
}

#[tokio::test]
async fn an_unsupported_method_lists_the_allowed_ones() {
    let response = send(crate::app(offline_state()), Method::DELETE, "/api/notes").await;

    assert_eq!(response.status(), StatusCode::METHOD_NOT_ALLOWED);
    assert_eq!(response.headers()["allow"], "GET,HEAD,POST");
    assert_eq!(
        body(response).await,
        json!({ "detail": "Method Not Allowed" })
    );
}

#[test]
fn the_api_description_lists_the_notes_contract() {
    let document = serde_json::to_value(crate::openapi()).unwrap();

    let notes = document["paths"]["/api/notes"].as_object().unwrap();
    assert_eq!(notes.keys().collect::<Vec<_>>(), ["get", "post"]);
    let schemas = &document["components"]["schemas"];
    assert_eq!(
        schemas["NoteRead"]["required"],
        json!(["id", "title", "created_at"])
    );
    assert_eq!(schemas["NoteCreate"]["required"], json!(["title"]));
}

fn references(value: &Value) -> Vec<String> {
    match value {
        Value::Object(fields) => fields
            .iter()
            .flat_map(|(name, inner)| match (name.as_str(), inner) {
                ("$ref", Value::String(target)) => vec![target.clone()],
                _ => references(inner),
            })
            .collect(),
        Value::Array(items) => items.iter().flat_map(references).collect(),
        _ => Vec::new(),
    }
}

#[test]
fn the_api_description_defines_everything_it_refers_to() {
    let document = serde_json::to_value(crate::openapi()).unwrap();

    for target in references(&document) {
        let path = target.strip_prefix('#').unwrap();
        assert!(document.pointer(path).is_some(), "{target} is not defined");
    }
}
