use std::time::Instant;

use axum::extract::{MatchedPath, Request};
use axum::http::{HeaderName, HeaderValue};
use axum::middleware::Next;
use axum::response::Response;
use tracing::{Instrument, info_span};

use crate::errors::crashed;
use crate::logs::{CURRENT_QUERIES, QueryCount};

pub const REQUEST_ID_HEADER: HeaderName = HeaderName::from_static("x-request-id");

pub async fn log_request(request: Request, next: Next) -> Response {
    let id = format!("{:016x}", rand::random::<u64>());
    let span = info_span!("request", request_id = id);
    let method = request.method().to_string();
    let path = request.uri().path().to_owned();
    let route = request
        .extensions()
        .get::<MatchedPath>()
        .map(|matched| matched.as_str().to_owned());
    let queries = QueryCount::default();
    let started = Instant::now();
    let answered = next.run(request).instrument(span.clone());
    let mut response = CURRENT_QUERIES.scope(queries.clone(), answered).await;
    let status = response.status();
    let milliseconds = started.elapsed().as_secs_f64() * 1000.0;
    let duration_ms = (milliseconds * 10.0).round() / 10.0;
    span.in_scope(|| {
        let (status, queries) = (status.as_u16(), queries.total());
        if response.status().is_server_error() {
            tracing::error!(method, path, route, status, duration_ms, queries, "request");
        } else {
            tracing::info!(method, path, route, status, duration_ms, queries, "request");
        }
    });
    match HeaderValue::from_str(&id) {
        Ok(value) => {
            response.headers_mut().insert(REQUEST_ID_HEADER, value);
            response
        }
        Err(_) => crashed(),
    }
}
