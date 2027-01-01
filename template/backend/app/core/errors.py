import re
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict

HTTP_METHODS = frozenset({"get", "put", "post", "delete", "options", "head", "patch", "trace"})
PATH_PARAMETER = re.compile(r"\\\{[^/}]+\\\}")


class ErrorDetail(BaseModel):
    """The body of an error response that is not a validation error."""

    model_config = ConfigDict(strict=True, frozen=True)

    detail: str


MALFORMED_BODY: dict[int | str, dict[str, Any]] = {
    status.HTTP_400_BAD_REQUEST: {
        "model": ErrorDetail,
        "description": "The request body could not be parsed.",
    },
}

NOT_FOUND: dict[int | str, dict[str, Any]] = {
    status.HTTP_404_NOT_FOUND: {
        "model": ErrorDetail,
        "description": "There is nothing with this id.",
    },
}


def allowed_methods(request: Request) -> list[str]:
    methods: set[str] = set()
    for template, operations in request.app.openapi()["paths"].items():
        pattern = PATH_PARAMETER.sub("[^/]+", re.escape(template))
        if re.fullmatch(pattern, request.url.path):
            methods.update(method.upper() for method in operations if method in HTTP_METHODS)
    return sorted(methods)


def method_not_allowed(request: Request, _: Exception) -> JSONResponse:
    return JSONResponse(
        ErrorDetail(detail="Method Not Allowed").model_dump(),
        status_code=status.HTTP_405_METHOD_NOT_ALLOWED,
        headers={"Allow": ", ".join(allowed_methods(request))},
    )


def install_error_handlers(application: FastAPI) -> None:
    application.add_exception_handler(status.HTTP_405_METHOD_NOT_ALLOWED, method_not_allowed)
