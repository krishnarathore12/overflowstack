use std::error::Error;

use shared::db::AppState;
use shared::logs;
use shared::settings::Settings;
use tokio::net::TcpListener;
use tokio::signal;

async fn stop_requested() {
    if signal::ctrl_c().await.is_err() {
        std::future::pending::<()>().await;
    }
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn Error>> {
    let settings = Settings::load()?;
    logs::install(settings.log_file.as_deref())?;
    let state = AppState::connect(&settings.database_url)?;
    let listener = TcpListener::bind(settings.address).await?;
    tracing::info!(address = %settings.address, "listening");
    axum::serve(listener, api::app(state))
        .with_graceful_shutdown(stop_requested())
        .await?;
    Ok(())
}
