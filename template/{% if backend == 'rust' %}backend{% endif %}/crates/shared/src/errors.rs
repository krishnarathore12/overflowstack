use std::backtrace::Backtrace;
use std::error::Error;
use std::iter::successors;

use axum::Json;
use axum::http::StatusCode;
use axum::response::{IntoResponse, Response};
use serde::Serialize;
use utoipa::{IntoResponses, ToSchema};

/// The body of an error response that is not a validation error.
#[derive(Debug, Serialize, ToSchema)]
pub struct ErrorDetail {
    pub detail: String,
}

/// One thing that is wrong with a request, and where it is.
#[derive(Debug, PartialEq, Eq, Serialize, ToSchema)]
pub struct ValidationProblem {
    pub loc: Vec<String>,
    pub msg: String,
}

/// The body of a response to a request that does not follow the rules.
#[derive(Debug, Serialize, ToSchema)]
pub struct ValidationErrors {
    pub detail: Vec<ValidationProblem>,
}

#[derive(Debug, IntoResponses)]
pub enum InvalidQuery {
    #[response(status = 422, description = "Validation Error")]
    Invalid(ValidationErrors),
}

#[derive(Debug, IntoResponses)]
pub enum InvalidBody {
    #[response(status = 400, description = "The request body could not be parsed.")]
    Malformed(ErrorDetail),
    #[response(status = 422, description = "Validation Error")]
    Invalid(ValidationErrors),
}

#[derive(Debug)]
pub enum ApiError {
    Malformed(String),
    Invalid(Vec<ValidationProblem>),
    NotFound,
    Crash {
        report: String,
        trace: Box<Backtrace>,
    },
}

pub type ApiResult<T> = Result<T, ApiError>;

impl<E: Error + 'static> From<E> for ApiError {
    fn from(error: E) -> Self {
        let causes: Vec<String> = successors(Some(&error as &dyn Error), |&cause| cause.source())
            .map(ToString::to_string)
            .collect();
        Self::Crash {
            report: causes.join(": "),
            trace: Box::new(Backtrace::force_capture()),
        }
    }
}

pub fn plain(status: StatusCode, detail: impl Into<String>) -> Response {
    let body = ErrorDetail {
        detail: detail.into(),
    };
    (status, Json(body)).into_response()
}

pub fn crashed() -> Response {
    plain(StatusCode::INTERNAL_SERVER_ERROR, "Internal Server Error")
}

impl IntoResponse for ApiError {
    fn into_response(self) -> Response {
        match self {
            Self::Malformed(detail) => plain(StatusCode::BAD_REQUEST, detail),
            Self::Invalid(detail) => (
                StatusCode::UNPROCESSABLE_ENTITY,
                Json(ValidationErrors { detail }),
            )
                .into_response(),
            Self::NotFound => plain(StatusCode::NOT_FOUND, "Not Found"),
            Self::Crash { report, trace } => {
                tracing::error!(exception = %format!("{trace}\n{report}"), "unhandled_error");
                crashed()
            }
        }
    }
}
