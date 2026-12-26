use std::backtrace::Backtrace;
use std::fmt;
use std::fs::{self, File, OpenOptions};
use std::io::{self, IsTerminal, Write};
use std::panic;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Arc, Mutex, PoisonError};

use chrono::{SecondsFormat, Utc};
use serde_json::{Map, Value};
use tracing::field::{Field, Visit};
use tracing::span::{Attributes, Id};
use tracing::{Event, Level, Subscriber};
use tracing_subscriber::Layer;
use tracing_subscriber::filter::Targets;
use tracing_subscriber::layer::{Context, SubscriberExt};
use tracing_subscriber::registry::LookupSpan;
use tracing_subscriber::util::SubscriberInitExt;

const LOG_FILE_MAX_BYTES: u64 = 5_000_000;
const QUERY_TARGET: &str = "sqlx::query";

#[derive(Default)]
struct Fields(Map<String, Value>);

impl Fields {
    fn insert(&mut self, field: &Field, value: Value) {
        let name = if field.name() == "message" {
            "event"
        } else {
            field.name()
        };
        self.0.insert(name.to_owned(), value);
    }
}

impl Visit for Fields {
    fn record_debug(&mut self, field: &Field, value: &dyn fmt::Debug) {
        self.insert(field, format!("{value:?}").into());
    }

    fn record_str(&mut self, field: &Field, value: &str) {
        self.insert(field, value.into());
    }

    fn record_u64(&mut self, field: &Field, value: u64) {
        self.insert(field, value.into());
    }

    fn record_i64(&mut self, field: &Field, value: i64) {
        self.insert(field, value.into());
    }

    fn record_f64(&mut self, field: &Field, value: f64) {
        self.insert(field, value.into());
    }

    fn record_bool(&mut self, field: &Field, value: bool) {
        self.insert(field, value.into());
    }
}

pub struct JsonLines<W> {
    writer: Mutex<W>,
}

impl<W: Write> JsonLines<W> {
    pub const fn new(writer: W) -> Self {
        Self {
            writer: Mutex::new(writer),
        }
    }
}

impl<S, W> Layer<S> for JsonLines<W>
where
    S: Subscriber + for<'span> LookupSpan<'span>,
    W: Write + 'static,
{
    fn on_new_span(&self, attributes: &Attributes<'_>, id: &Id, context: Context<'_, S>) {
        let mut fields = Fields::default();
        attributes.record(&mut fields);
        if let Some(span) = context.span(id) {
            span.extensions_mut().replace(fields);
        }
    }

    fn on_event(&self, event: &Event<'_>, context: Context<'_, S>) {
        let mut line = Fields::default();
        for span in context.event_scope(event).into_iter().flatten() {
            if let Some(fields) = span.extensions().get::<Fields>() {
                line.0.extend(fields.0.clone());
            }
        }
        event.record(&mut line);
        let metadata = event.metadata();
        let time = Utc::now().to_rfc3339_opts(SecondsFormat::Micros, true);
        line.0.insert("timestamp".to_owned(), time.into());
        line.0.insert(
            "level".to_owned(),
            metadata.level().as_str().to_lowercase().into(),
        );
        line.0.insert("logger".to_owned(), metadata.target().into());
        let mut writer = self.writer.lock().unwrap_or_else(PoisonError::into_inner);
        let _ = writer.write_all(format!("{}\n", Value::Object(line.0)).as_bytes());
    }
}

#[derive(Clone, Debug, Default)]
pub struct QueryCount(Arc<AtomicU64>);

impl QueryCount {
    pub fn total(&self) -> u64 {
        self.0.load(Ordering::Relaxed)
    }
}

tokio::task_local! {
    pub static CURRENT_QUERIES: QueryCount;
}

struct CountQueries;

impl<S: Subscriber> Layer<S> for CountQueries {
    fn on_event(&self, _: &Event<'_>, _: Context<'_, S>) {
        let _ = CURRENT_QUERIES.try_with(|QueryCount(total)| total.fetch_add(1, Ordering::Relaxed));
    }
}

fn only_queries() -> Targets {
    Targets::new().with_target(QUERY_TARGET, Level::DEBUG)
}

fn all_but_queries() -> Targets {
    Targets::new()
        .with_default(Level::INFO)
        .with_target(QUERY_TARGET, Level::WARN)
}

pub fn json_subscriber<W: Write + Send + 'static>(writer: W) -> impl Subscriber + Send + Sync {
    tracing_subscriber::registry()
        .with(CountQueries.with_filter(only_queries()))
        .with(JsonLines::new(writer).with_filter(all_but_queries()))
}

pub fn log_panics() {
    panic::set_hook(Box::new(|panicked| {
        let trace = Backtrace::force_capture();
        tracing::error!(exception = %format!("{trace}\n{panicked}"), "unhandled_error");
    }));
}

pub fn install(log_file: Option<&Path>) -> io::Result<()> {
    let interactive = io::stderr().is_terminal();
    let file = log_file.map(RotatingFile::open).transpose()?;
    let plain = (file.is_none() && !interactive).then(io::stderr);
    let readable = interactive.then(|| tracing_subscriber::fmt::layer().with_writer(io::stderr));
    tracing_subscriber::registry()
        .with(CountQueries.with_filter(only_queries()))
        .with(file.map(|to| JsonLines::new(to).with_filter(all_but_queries())))
        .with(plain.map(|to| JsonLines::new(to).with_filter(all_but_queries())))
        .with(readable.with_filter(all_but_queries()))
        .init();
    log_panics();
    Ok(())
}

pub struct RotatingFile {
    path: PathBuf,
    file: File,
    size: u64,
}

impl RotatingFile {
    pub fn open(path: &Path) -> io::Result<Self> {
        if let Some(folder) = path.parent() {
            fs::create_dir_all(folder)?;
        }
        let file = OpenOptions::new().create(true).append(true).open(path)?;
        let size = file.metadata()?.len();
        Ok(Self {
            path: path.to_owned(),
            file,
            size,
        })
    }

    fn rotate(&mut self) -> io::Result<()> {
        let mut older = self.path.clone().into_os_string();
        older.push(".1");
        fs::rename(&self.path, older)?;
        *self = Self::open(&self.path)?;
        Ok(())
    }
}

impl Write for RotatingFile {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        self.write_all(bytes)?;
        Ok(bytes.len())
    }

    fn write_all(&mut self, bytes: &[u8]) -> io::Result<()> {
        if self.size > LOG_FILE_MAX_BYTES {
            self.rotate()?;
        }
        self.size += bytes.len() as u64;
        self.file.write_all(bytes)
    }

    fn flush(&mut self) -> io::Result<()> {
        self.file.flush()
    }
}
