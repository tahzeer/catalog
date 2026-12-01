"""Problem details, RFC 9457.

Every failure the API can produce has a type URI and a fixed status, so a client
can branch on the type instead of parsing prose.
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

PROBLEM_BASE = "https://catalog.dev/errors"

# code -> (status, title)
STATUS: dict[str, tuple[int, str]] = {
    "unauthorized": (401, "Authentication required"),
    "forbidden": (403, "Not permitted"),
    "not-found": (404, "Not found"),
    "bad-request": (400, "Malformed request"),
    "schema-invalid": (422, "Data does not match template schema"),
    "compile-failed": (422, "Template failed to compile"),
    "payload-too-large": (413, "Request payload too large"),
    "rate-limited": (429, "Too many requests"),
    "version-yanked": (422, "Version is yanked"),
    "engine-unavailable": (422, "Engine is not available"),
    "conflict": (409, "Conflict"),
    "gone": (410, "Gone"),
    "unavailable": (503, "Service unavailable"),
    "internal": (500, "Internal server error"),
}


class FieldError(BaseModel):
    pointer: str
    keyword: str
    message: str


class Problem(BaseModel):
    type: str
    title: str
    status: int
    detail: str | None = None
    instance: str | None = None
    errors: list[FieldError] = Field(default_factory=list)


class CatalogError(Exception):
    """Raise anywhere; the handler turns it into a problem response."""

    def __init__(
        self,
        code: str,
        detail: str | None = None,
        *,
        instance: str | None = None,
        errors: list[FieldError] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        if code not in STATUS:
            raise ValueError(f"unknown error code: {code!r}")
        self.code = code
        self.detail = detail
        self.instance = instance
        self.errors = errors or []
        self.headers = headers or {}
        super().__init__(detail or code)

    @property
    def status(self) -> int:
        return STATUS[self.code][0]

    def problem(self) -> Problem:
        status, title = STATUS[self.code]
        return Problem(
            type=f"{PROBLEM_BASE}/{self.code}",
            title=title,
            status=status,
            detail=self.detail,
            instance=self.instance,
            errors=self.errors,
        )


def problem_response(problem: Problem, headers: dict[str, str] | None = None) -> JSONResponse:
    payload: dict[str, Any] = problem.model_dump(exclude_none=True)
    if not payload.get("errors"):
        payload.pop("errors", None)
    return JSONResponse(
        status_code=problem.status,
        content=payload,
        media_type="application/problem+json",
        headers=headers,
    )


def install_handlers(app: FastAPI) -> None:
    @app.exception_handler(CatalogError)
    async def _catalog_error(_: Request, exc: CatalogError) -> JSONResponse:
        return problem_response(exc.problem(), exc.headers)

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [
            FieldError(
                pointer="/" + "/".join(str(part) for part in item.get("loc", ())[1:])
                if len(item.get("loc", ())) > 1
                else "/",
                keyword=str(item.get("type", "invalid")),
                message=str(item.get("msg", "invalid value")),
            )
            for item in exc.errors()
        ]
        return problem_response(
            Problem(
                type=f"{PROBLEM_BASE}/bad-request",
                title=STATUS["bad-request"][1],
                status=400,
                detail="request did not match the expected shape",
                errors=errors,
            )
        )

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception) -> JSONResponse:
        return problem_response(
            Problem(
                type=f"{PROBLEM_BASE}/internal",
                title=STATUS["internal"][1],
                status=500,
                detail="unexpected error",
            )
        )
