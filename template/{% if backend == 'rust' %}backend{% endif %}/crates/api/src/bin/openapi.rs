use std::error::Error;
use std::io::{Write, stdout};

fn main() -> Result<(), Box<dyn Error>> {
    let document = serde_json::to_value(api::openapi())?;
    writeln!(stdout(), "{}", serde_json::to_string_pretty(&document)?)?;
    Ok(())
}
