use std::fs;
use std::net::TcpStream;
use std::process::{Child, Command, Stdio};
use std::thread::sleep;
use std::time::{Duration, Instant};

use crate::db::Throwaway;
use crate::e2e::build_api;
use crate::logs;
use crate::project::{Outcome, command, exit_code, free_port, root};

const SCHEMATHESIS: &str = "schemathesis==4.36.5";
const START_TIMEOUT: Duration = Duration::from_secs(60);

struct Server(Child);

impl Drop for Server {
    fn drop(&mut self) {
        let _ = self.0.kill();
        let _ = self.0.wait();
    }
}

impl Server {
    fn wait_until_ready(&mut self, port: u16) -> Result<(), String> {
        let started = Instant::now();
        while TcpStream::connect(("127.0.0.1", port)).is_err() {
            if started.elapsed() > START_TIMEOUT || matches!(self.0.try_wait(), Ok(Some(_))) {
                return Err("The API did not start. Run `make dev-api` to see why.".to_owned());
            }
            sleep(Duration::from_millis(50));
        }
        Ok(())
    }
}

pub fn run(words: &[&str]) -> Outcome {
    let log_file = root().join(".logs/fuzz.jsonl");
    let _ = fs::remove_file(&log_file);
    let api = build_api()?;
    let database = Throwaway::migrated("fuzz")?;
    let port = free_port()?;
    let mut server = Server(
        Command::new(api)
            .env("DATABASE_URL", &database.url)
            .env("LOG_FILE", &log_file)
            .env("API_PORT", port.to_string())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()?,
    );
    server.wait_until_ready(port)?;
    let address = format!("http://127.0.0.1:{port}/api/openapi.json");
    let mut fuzzer = command(
        &[
            "uvx",
            "--python",
            "3.13",
            SCHEMATHESIS,
            "run",
            &address,
            "--max-examples",
            "100",
        ],
        &root(),
    );
    fuzzer.args(["--generation-database", "none", "--no-color"]);
    if !words.contains(&"--explore") {
        fuzzer.args(["--seed", "1"]);
    }
    let status = fuzzer.status()?;
    drop(server);
    if !status.success() {
        logs::command(&["--source", "fuzz", "--errors", "--last", "3"])?;
    }
    Ok(exit_code(status))
}
