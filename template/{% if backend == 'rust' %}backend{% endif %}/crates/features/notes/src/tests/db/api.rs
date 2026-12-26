use axum::Router;
use axum::body::{Body, to_bytes};
use axum::http::{Request, StatusCode};
use chrono::{DateTime, TimeDelta, Utc};
use serde_json::{Value, json};
use shared::db::AppState;
use sqlx::PgPool;
use tower::ServiceExt;

struct Client(Router);

impl Client {
    fn new(pool: PgPool) -> Self {
        Self(crate::router().with_state(AppState { pool }).into())
    }

    async fn send(&self, request: Request<Body>) -> (StatusCode, Value) {
        let response = self.0.clone().oneshot(request).await.unwrap();
        let status = response.status();
        let body = to_bytes(response.into_body(), usize::MAX).await.unwrap();
        (status, serde_json::from_slice(&body).unwrap())
    }

    async fn get(&self, query: &str) -> (StatusCode, Value) {
        let request = Request::get(format!("/notes{query}")).body(Body::empty());
        self.send(request.unwrap()).await
    }

    async fn post(&self, payload: &Value) -> (StatusCode, Value) {
        let request = Request::post("/notes").body(Body::from(payload.to_string()));
        self.send(request.unwrap()).await
    }

    async fn add(&self, titles: &[&str]) {
        for title in titles {
            let (status, _) = self.post(&json!({ "title": title })).await;
            assert_eq!(status, StatusCode::CREATED);
        }
    }

    async fn titles(&self, query: &str) -> Vec<String> {
        let (_, page) = self.get(query).await;
        let items = page["items"].as_array().unwrap();
        items
            .iter()
            .map(|note| note["title"].as_str().unwrap().to_owned())
            .collect()
    }
}

#[sqlx::test(migrator = "shared::db::MIGRATOR")]
async fn the_list_is_empty_before_any_note_exists(pool: PgPool) {
    let answer = Client::new(pool).get("").await;

    assert_eq!(answer, (StatusCode::OK, json!({ "items": [], "pages": 0 })));
}

#[sqlx::test(migrator = "shared::db::MIGRATOR")]
async fn create_returns_201_and_the_stored_note(pool: PgPool) {
    let client = Client::new(pool);

    let (status, note) = client.post(&json!({ "title": "Buy milk" })).await;

    assert_eq!(status, StatusCode::CREATED);
    assert_eq!(note["title"], "Buy milk");
    assert!(note["id"].is_i64());
    let created: DateTime<Utc> = note["created_at"].as_str().unwrap().parse().unwrap();
    assert!((Utc::now() - created).abs() < TimeDelta::minutes(1));
    let listed = client.get("").await;
    assert_eq!(listed.1, json!({ "items": [note], "pages": 1 }));
}

#[sqlx::test(migrator = "shared::db::MIGRATOR")]
async fn a_page_holds_20_notes_and_the_next_page_holds_the_rest(pool: PgPool) {
    let client = Client::new(pool);
    let titles: Vec<String> = (1..=21).map(|number| format!("note {number}")).collect();
    let (first, rest) = titles.split_at(1);
    client.add(&[first[0].as_str()]).await;
    assert_eq!(client.get("").await.1["pages"], 1);
    client
        .add(&rest[..19].iter().map(String::as_str).collect::<Vec<_>>())
        .await;
    assert_eq!(client.get("").await.1["pages"], 1);
    client.add(&[rest[19].as_str()]).await;

    let newest_first: Vec<String> = rest.iter().rev().cloned().collect();
    assert_eq!(client.titles("?page=1").await, newest_first);
    assert_eq!(client.titles("?page=2").await, ["note 1"]);
    assert_eq!(
        client.get("?page=9").await.1,
        json!({ "items": [], "pages": 2 })
    );
}

#[sqlx::test(migrator = "shared::db::MIGRATOR")]
async fn the_filter_matches_plain_text_in_any_case(pool: PgPool) {
    let client = Client::new(pool);
    client
        .add(&["Buy milk", "MILKSHAKE", "100% done", "100 done"])
        .await;

    assert_eq!(client.titles("?q=milk").await, ["MILKSHAKE", "Buy milk"]);
    assert_eq!(client.titles("?q=0%25").await, ["100% done"]);
}

#[sqlx::test(migrator = "shared::db::MIGRATOR")]
async fn an_invalid_page_or_filter_returns_422(pool: PgPool) {
    let client = Client::new(pool);
    let too_long = format!("?q={}", "a".repeat(201));

    for query in [
        "?page=0",
        "?page=10001",
        "?page=two",
        "?q=nul%00",
        &too_long,
    ] {
        assert_eq!(
            client.get(query).await.0,
            StatusCode::UNPROCESSABLE_ENTITY,
            "{query}"
        );
    }
}

#[sqlx::test(migrator = "shared::db::MIGRATOR")]
async fn an_invalid_payload_is_refused_and_stores_nothing(pool: PgPool) {
    let client = Client::new(pool);

    for payload in [
        json!({ "title": " " }),
        json!({}),
        json!({ "title": "ok", "colour": "red" }),
    ] {
        assert_eq!(
            client.post(&payload).await.0,
            StatusCode::UNPROCESSABLE_ENTITY,
            "{payload}"
        );
    }
    assert_eq!(client.get("").await.1["pages"], 0);
}
