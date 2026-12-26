use axum::http::Method;
use shared::db::{AppState, MIGRATOR};
use sqlx::PgPool;

use super::http::send;
use super::log::Captured;

#[sqlx::test(migrator = "MIGRATOR")]
async fn the_request_line_counts_database_queries(pool: PgPool) {
    let (log, _guard) = Captured::start();

    send(crate::app(AppState { pool }), Method::GET, "/api/notes").await;

    let lines = log.lines();
    assert_eq!(lines[0]["route"], "/api/notes");
    assert_eq!(lines[0]["queries"], 2);
}

#[sqlx::test(migrator = "MIGRATOR")]
async fn every_migration_can_be_undone_and_applied_again(pool: PgPool) {
    MIGRATOR.undo(&pool, 0).await.unwrap();
    let left = sqlx::query_scalar!(
        r#"SELECT count(*) AS "total!" FROM information_schema.tables
        WHERE table_schema = 'public' AND table_name <> '_sqlx_migrations'"#
    )
    .fetch_one(&pool)
    .await
    .unwrap();
    assert_eq!(left, 0);
    MIGRATOR.run(&pool).await.unwrap();
}
