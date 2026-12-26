use std::io::{self, Write};
use std::sync::{Arc, Mutex};

use axum::extract::Path;
use axum::http::{Method, StatusCode};
use axum::response::Response;
use axum::routing::get;
use serde_json::{Value, json};
use shared::errors::ApiResult;
use shared::logs::{json_subscriber, log_panics};
use tracing::subscriber::{DefaultGuard, set_default};

use super::http::{body, offline_state, send};

#[derive(Clone, Default)]
pub(super) struct Captured(Arc<Mutex<Vec<u8>>>);

impl Write for Captured {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        self.0.lock().unwrap().extend_from_slice(bytes);
        Ok(bytes.len())
    }

    fn flush(&mut self) -> io::Result<()> {
        Ok(())
    }
}

impl Captured {
    pub(super) fn start() -> (Self, DefaultGuard) {
        let captured = Self::default();
        let guard = set_default(json_subscriber(captured.clone()));
        (captured, guard)
    }

    pub(super) fn lines(&self) -> Vec<Value> {
        let bytes = self.0.lock().unwrap();
        let text = String::from_utf8(bytes.clone()).unwrap();
        text.lines()
            .map(|line| serde_json::from_str(line).unwrap())
            .collect()
    }
}

fn request_id(response: &Response) -> String {
    response.headers()["x-request-id"]
        .to_str()
        .unwrap()
        .to_owned()
}

async fn breaks(Path(item): Path<u32>) -> ApiResult<()> {
    tracing::info!(item, "about_to_fail");
    assert_ne!(item, 7, "planted panic");
    Err(io::Error::other("planted error"))?
}

#[tokio::test]
async fn each_request_logs_one_line_with_the_id_the_client_received() {
    let (log, _guard) = Captured::start();

    let response = send(crate::app(offline_state()), Method::GET, "/api/health").await;

    let lines = log.lines();
    assert_eq!(lines.len(), 1);
    let line = &lines[0];
    assert_eq!(line["request_id"], request_id(&response));
    assert_eq!(line["event"], "request");
    assert_eq!(line["level"], "info");
    assert_eq!(
        json!([
            line["method"],
            line["path"],
            line["route"],
            line["status"],
            line["queries"]
        ]),
        json!(["GET", "/api/health", "/api/health", 200, 0])
    );
    assert!(line["duration_ms"].as_f64().unwrap() >= 0.0);
}

#[tokio::test]
async fn an_unknown_path_is_logged_without_a_route() {
    let (log, _guard) = Captured::start();

    let response = send(crate::app(offline_state()), Method::GET, "/api/nothing").await;

    assert_eq!(response.status(), StatusCode::NOT_FOUND);
    assert_eq!(log.lines()[0].get("route"), None);
    assert_eq!(body(response).await, json!({ "detail": "Not Found" }));
}

#[tokio::test]
async fn a_crash_returns_500_and_logs_the_trace_under_the_same_id() {
    log_panics();
    for (item, message) in [(7, "planted panic"), (8, "planted error")] {
        let (log, _guard) = Captured::start();
        let (router, _) = crate::routes();
        let app = crate::assemble(
            router.route("/api/broken/{item}", get(breaks)),
            offline_state(),
        );

        let response = send(app, Method::GET, &format!("/api/broken/{item}")).await;

        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let id = request_id(&response);
        assert_eq!(
            body(response).await,
            json!({ "detail": "Internal Server Error" })
        );
        let lines = log.lines();
        assert_eq!(lines.len(), 3);
        assert!(lines.iter().all(|line| line["request_id"] == id));
        assert_eq!(lines[0]["item"], item);
        let trace = lines[1]["exception"].as_str().unwrap();
        assert!(
            trace.contains(message) && trace.contains("src/tests/log.rs"),
            "{trace}"
        );
        assert_eq!(lines[2]["route"], "/api/broken/{item}");
        assert_eq!(lines[2]["level"], "error");
    }
}
