use std::env;
use std::fs;
use std::net::{SocketAddr, TcpListener, TcpStream};
use std::os::unix::fs::PermissionsExt;
use std::time::Duration;

use regex::Regex;
use sha2::{Digest, Sha256};

use crate::project::{Outcome, root};

const FIRST_PORTS: [u16; 3] = [15_000, 20_000, 25_000];
const SLOTS: u16 = 5_000;
const PROBE_TIMEOUT: Duration = Duration::from_millis(200);

fn is_free(port: u16) -> bool {
    let address = SocketAddr::from(([127, 0, 0, 1], port));
    TcpStream::connect_timeout(&address, PROBE_TIMEOUT).is_err()
        && TcpListener::bind(address).is_ok()
}

fn choose_ports(seed: u32) -> Result<[u16; 3], String> {
    let start = u16::try_from(seed % u32::from(SLOTS)).unwrap_or_default();
    (0..SLOTS)
        .map(|step| FIRST_PORTS.map(|first| first + (start + step) % SLOTS))
        .find(|ports| ports.iter().all(|&port| is_free(port)))
        .ok_or_else(|| "No free ports between 15000 and 29999.".to_owned())
}

pub fn write() -> Outcome {
    let path = root().join(".env");
    if path.exists() {
        println!("Keeping the .env that is already here.");
        return Ok(0);
    }
    let folder = root().canonicalize()?;
    let digest: String = Sha256::digest(folder.to_string_lossy().as_bytes())
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect();
    let [db_port, api_port, web_port] = choose_ports(u32::from_str_radix(&digest[..8], 16)?)?;
    let password = &digest[8..32];
    let folder_name = folder
        .file_name()
        .unwrap_or_default()
        .to_string_lossy()
        .to_lowercase();
    let dashed = Regex::new("[^a-z0-9]+")?
        .replace_all(&folder_name, "-")
        .into_owned();
    let name = Some(dashed.trim_matches('-'))
        .filter(|name| !name.is_empty())
        .unwrap_or("app");
    let given = env::var("DATABASE_URL").ok().filter(|url| !url.is_empty());
    let own = format!("postgres://app:{password}@localhost:{db_port}/app");
    let database_url = given.as_ref().unwrap_or(&own);
    let suffix = &digest[digest.len() - 6..];
    fs::write(
        &path,
        format!(
            "COMPOSE_PROJECT_NAME={name}-{suffix}\nDB_PORT={db_port}\nDB_PASSWORD={password}\n\
            DATABASE_URL={database_url}\nAPI_PORT={api_port}\nWEB_PORT={web_port}\n"
        ),
    )?;
    fs::set_permissions(&path, fs::Permissions::from_mode(0o600))?;
    println!("Wrote .env: website on port {web_port}, API on {api_port}.");
    if given.is_some() {
        println!("The database is the one in your DATABASE_URL.");
    } else {
        println!("This folder has its own Postgres, on port {db_port}.");
    }
    Ok(0)
}
