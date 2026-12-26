use std::collections::HashMap;
use std::env;
use std::fmt;
use std::net::{IpAddr, Ipv4Addr, SocketAddr};
use std::path::{Path, PathBuf};
use std::str::FromStr;

const ENV_FILE: &str = concat!(env!("CARGO_MANIFEST_DIR"), "/../../../.env");
const DEFAULT_PORT: u16 = 8000;

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Settings {
    pub database_url: String,
    pub log_file: Option<PathBuf>,
    pub address: SocketAddr,
}

#[derive(Debug, PartialEq, Eq)]
pub struct SettingsError {
    names: Vec<&'static str>,
}

impl fmt::Display for SettingsError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        let names = self.names.join(", ");
        write!(
            formatter,
            "Missing or invalid: {names}. Run `make setup`, which writes .env, or set it."
        )
    }
}

impl std::error::Error for SettingsError {}

struct Values {
    found: HashMap<String, String>,
    wrong: Vec<&'static str>,
}

impl Values {
    fn text(&self, name: &str) -> Option<&String> {
        self.found.get(name).filter(|value| !value.is_empty())
    }

    fn parsed<T: FromStr>(&mut self, name: &'static str) -> Option<T> {
        let parsed = self.text(name)?.parse();
        if parsed.is_err() {
            self.wrong.push(name);
        }
        parsed.ok()
    }
}

impl Settings {
    pub fn load() -> Result<Self, SettingsError> {
        Self::from_sources(Path::new(ENV_FILE), env::vars())
    }

    pub fn from_sources(
        file: &Path,
        environment: impl IntoIterator<Item = (String, String)>,
    ) -> Result<Self, SettingsError> {
        let from_file = dotenvy::from_path_iter(file)
            .into_iter()
            .flatten()
            .flatten();
        let set = environment
            .into_iter()
            .filter(|(_, value)| !value.is_empty());
        let mut values = Values {
            found: from_file.chain(set).collect(),
            wrong: Vec::new(),
        };
        let host = values
            .parsed("API_HOST")
            .unwrap_or(IpAddr::V4(Ipv4Addr::LOCALHOST));
        let port = values.parsed("API_PORT").unwrap_or(DEFAULT_PORT);
        let log_file = values.text("LOG_FILE").map(PathBuf::from);
        match values.text("DATABASE_URL").cloned() {
            Some(database_url) if values.wrong.is_empty() => Ok(Self {
                database_url,
                log_file,
                address: SocketAddr::new(host, port),
            }),
            Some(_) => Err(SettingsError {
                names: values.wrong,
            }),
            None => {
                values.wrong.insert(0, "DATABASE_URL");
                Err(SettingsError {
                    names: values.wrong,
                })
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use std::path::Path;

    use super::{Settings, SettingsError};

    const FILE: &str = concat!(env!("CARGO_MANIFEST_DIR"), "/src/fixtures/settings.env");

    fn set(pairs: &[(&str, &str)]) -> Vec<(String, String)> {
        pairs
            .iter()
            .map(|(name, value)| ((*name).to_owned(), (*value).to_owned()))
            .collect()
    }

    #[test]
    fn there_is_no_default_database() {
        let problem = Settings::from_sources(Path::new("/nowhere/.env"), []).unwrap_err();

        assert_eq!(
            problem.to_string(),
            "Missing or invalid: DATABASE_URL. Run `make setup`, which writes .env, or set it."
        );
    }

    #[test]
    fn the_database_is_read_from_the_env_file() {
        let settings = Settings::from_sources(Path::new(FILE), []).unwrap();

        assert_eq!(settings.database_url, "postgres://from-file/app");
        assert_eq!(settings.address.to_string(), "127.0.0.1:8123");
    }

    #[test]
    fn the_environment_wins_over_the_env_file_unless_it_is_empty() {
        let environment = set(&[("DATABASE_URL", "postgres://set/app"), ("API_PORT", "")]);
        let settings = Settings::from_sources(Path::new(FILE), environment).unwrap();

        assert_eq!(settings.database_url, "postgres://set/app");
        assert_eq!(settings.address.port(), 8123);
    }

    #[test]
    fn a_port_that_is_not_a_number_is_refused() {
        let environment = set(&[("API_PORT", "web")]);
        let problem = Settings::from_sources(Path::new(FILE), environment).unwrap_err();

        assert_eq!(
            problem,
            SettingsError {
                names: vec!["API_PORT"]
            }
        );
    }
}
