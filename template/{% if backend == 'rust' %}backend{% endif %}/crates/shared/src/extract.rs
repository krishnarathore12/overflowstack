use axum::body::Bytes;
use axum::extract::{FromRequest, FromRequestParts, Request};
use axum::http::request::Parts;
use garde::Validate;
use serde::de::DeserializeOwned;
use serde_json::error::Category;

use crate::errors::{ApiError, ValidationProblem};

#[derive(Debug)]
pub struct Body<T>(pub T);

#[derive(Debug)]
pub struct Params<T>(pub T);

fn problem(place: &str, field: &str, message: String) -> ValidationProblem {
    let field = Some(field).filter(|name| !name.is_empty());
    ValidationProblem {
        loc: [Some(place), field]
            .into_iter()
            .flatten()
            .map(ToOwned::to_owned)
            .collect(),
        msg: message,
    }
}

fn checked<T: Validate<Context = ()>>(place: &str, value: T) -> Result<T, ApiError> {
    match value.validate() {
        Ok(()) => Ok(value),
        Err(report) => Err(ApiError::Invalid(
            report
                .iter()
                .map(|(path, error)| problem(place, &path.to_string(), error.to_string()))
                .collect(),
        )),
    }
}

impl<S, T> FromRequest<S> for Body<T>
where
    S: Send + Sync,
    T: DeserializeOwned + Validate<Context = ()>,
{
    type Rejection = ApiError;

    async fn from_request(request: Request, state: &S) -> Result<Self, Self::Rejection> {
        let bytes = Bytes::from_request(request, state)
            .await
            .map_err(|rejection| ApiError::Malformed(rejection.body_text()))?;
        let value = serde_json::from_slice(&bytes).map_err(|error| match error.classify() {
            Category::Data => ApiError::Invalid(vec![problem("body", "", error.to_string())]),
            Category::Io | Category::Syntax | Category::Eof => {
                ApiError::Malformed("The request body is not valid JSON.".to_owned())
            }
        })?;
        checked("body", value).map(Self)
    }
}

impl<S, T> FromRequestParts<S> for Params<T>
where
    S: Send + Sync,
    T: DeserializeOwned + Validate<Context = ()>,
{
    type Rejection = ApiError;

    async fn from_request_parts(parts: &mut Parts, _: &S) -> Result<Self, Self::Rejection> {
        let query = parts.uri.query().unwrap_or_default();
        let value = serde_urlencoded::from_str(query)
            .map_err(|error| ApiError::Invalid(vec![problem("query", "", error.to_string())]))?;
        checked("query", value).map(Self)
    }
}
