mod contract;
mod db;
mod design;
mod dev;
mod doctor;
mod e2e;
mod environment;
mod feature;
mod fuzz;
mod imports;
mod logs;
mod migrations;
mod project;
mod proofs;
mod queries;
mod ratchet;
mod routes;
mod sample_data;
mod structure;
mod verify;

use std::env;
use std::process::ExitCode;

const USAGE: &str = "Commands: contract, db, design-approved, dev, doctor, e2e, environment, feature, fuzz, imports, logs, \
    migration-report, proofs, queries, ratchet, routes, sample-data, structure, verify. `make help` lists the ones to use.";

fn main() -> ExitCode {
    let given: Vec<String> = env::args().skip(1).collect();
    let words: Vec<&str> = given.iter().map(String::as_str).collect();
    let outcome = match words.as_slice() {
        ["contract"] => contract::check(),
        ["db", rest @ ..] => db::manage(rest),
        ["design-approved", rest @ ..] => design::approve(rest),
        ["dev"] => dev::serve(),
        ["doctor"] => doctor::check(),
        ["e2e", rest @ ..] => e2e::run(rest),
        ["environment"] => environment::write(),
        ["feature", rest @ ..] => feature::create(rest),
        ["fuzz", rest @ ..] => fuzz::run(rest),
        ["imports"] => imports::check(),
        ["logs", rest @ ..] => logs::command(rest),
        ["migration-report", rest @ ..] => migrations::report(rest),
        ["proofs", rest @ ..] => proofs::manage(rest),
        ["queries", rest @ ..] => queries::run(rest),
        ["ratchet", rest @ ..] => ratchet::check(rest),
        ["routes"] => routes::check(),
        ["sample-data"] => sample_data::check(),
        ["structure"] => structure::check(),
        ["verify", rest @ ..] => verify::command(rest),
        _ => {
            println!("{USAGE}");
            Ok(2)
        }
    };
    match outcome {
        Ok(code) => ExitCode::from(code),
        Err(problem) => {
            println!("{problem}");
            ExitCode::from(1)
        }
    }
}
