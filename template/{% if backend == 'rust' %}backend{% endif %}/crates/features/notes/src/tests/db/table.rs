use sqlx::PgPool;

async fn is_stored(pool: &PgPool, title: Option<&str>) -> bool {
    sqlx::query!("INSERT INTO notes (title) VALUES ($1)", title as _)
        .execute(pool)
        .await
        .is_ok()
}

#[sqlx::test(migrator = "shared::db::MIGRATOR")]
async fn the_database_rejects_titles_the_api_would_reject(pool: PgPool) {
    let too_long = "a".repeat(201);
    for title in [None, Some(""), Some("   "), Some(too_long.as_str())] {
        assert!(!is_stored(&pool, title).await, "{title:?}");
    }
    assert!(is_stored(&pool, Some("Buy milk")).await);
}
