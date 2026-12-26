use std::collections::BTreeMap;
use std::env;
use std::io::Read;
use std::process::Stdio;
use std::sync::{Arc, Condvar, Mutex, MutexGuard, PoisonError};
use std::thread::{self, available_parallelism};
use std::time::Instant;

use crate::project::{command, exit_code};
use crate::verify::checks::Check;

const DEFAULT_JOBS: usize = 8;

#[derive(Clone, Default)]
pub struct Finished {
    pub exit: u8,
    pub seconds: f64,
    pub output: String,
}

struct Board {
    finished: BTreeMap<String, Finished>,
    selected: Vec<String>,
    free: usize,
}

pub struct Running {
    board: Arc<(Mutex<Board>, Condvar)>,
}

fn jobs() -> usize {
    let wanted = env::var("VERIFY_JOBS")
        .ok()
        .and_then(|text| text.parse::<usize>().ok());
    let cores = available_parallelism().map_or(2, usize::from);
    wanted.map_or_else(|| cores.min(DEFAULT_JOBS), |jobs| jobs.max(1))
}

fn locked(board: &Mutex<Board>) -> MutexGuard<'_, Board> {
    board.lock().unwrap_or_else(PoisonError::into_inner)
}

fn run(check: &Check) -> Finished {
    let started = Instant::now();
    let done = std::io::pipe().and_then(|(mut reader, writer)| {
        let mut process = command(&check.command, &check.folder);
        process
            .stdin(Stdio::null())
            .stdout(writer.try_clone()?)
            .stderr(writer);
        for (name, value) in &check.environment {
            process.env(name, value);
        }
        let mut child = process.spawn()?;
        drop(process);
        let mut bytes = Vec::new();
        reader.read_to_end(&mut bytes)?;
        Ok((
            exit_code(child.wait()?),
            String::from_utf8_lossy(&bytes).into_owned(),
        ))
    });
    let seconds = started.elapsed().as_secs_f64();
    match done {
        Ok((exit, output)) => Finished {
            exit,
            seconds,
            output,
        },
        Err(problem) => Finished {
            exit: 127,
            seconds,
            output: format!("could not run {}: {problem}", check.command[0]),
        },
    }
}

fn run_when_ready(check: &Check, shared: &(Mutex<Board>, Condvar)) {
    let (board, changed) = shared;
    let mut state = locked(board);
    let blocked = loop {
        let awaited: Vec<&String> = check
            .after
            .iter()
            .filter(|name| state.selected.contains(name))
            .collect();
        let failed = awaited.iter().find(|name| {
            state
                .finished
                .get(**name)
                .is_some_and(|done| done.exit != 0)
        });
        if let Some(name) = failed {
            break Some((*name).clone());
        }
        if state.free > 0
            && awaited
                .iter()
                .all(|name| state.finished.contains_key(*name))
        {
            break None;
        }
        state = changed.wait(state).unwrap_or_else(PoisonError::into_inner);
    };
    let finished = if let Some(name) = blocked {
        Finished {
            exit: 1,
            seconds: 0.0,
            output: format!("not run, because the check it depends on failed: {name}"),
        }
    } else {
        state.free -= 1;
        drop(state);
        let finished = run(check);
        state = locked(board);
        state.free += 1;
        finished
    };
    state.finished.insert(check.name.clone(), finished);
    changed.notify_all();
}

pub fn start(checks: Vec<Check>) -> Running {
    let board = Board {
        finished: BTreeMap::new(),
        selected: checks.iter().map(|check| check.name.clone()).collect(),
        free: jobs(),
    };
    let board = Arc::new((Mutex::new(board), Condvar::new()));
    for check in checks {
        let board = Arc::clone(&board);
        thread::spawn(move || run_when_ready(&check, &board));
    }
    Running { board }
}

impl Running {
    pub fn wait_for(&self, name: &str) -> Finished {
        let (board, changed) = &*self.board;
        let mut state = locked(board);
        loop {
            if let Some(finished) = state.finished.get(name) {
                return finished.clone();
            }
            state = changed.wait(state).unwrap_or_else(PoisonError::into_inner);
        }
    }
}
