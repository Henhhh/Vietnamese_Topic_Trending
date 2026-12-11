"""Run from the repository root: uvicorn backend.app.main:app --reload"""
from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.app.config import ALLOWED_ORIGINS
from backend.app.routes import ApiError, router

app = FastAPI(title="Vietnamese Topic Trending API")
app.add_middleware(CORSMiddleware, allow_origins=ALLOWED_ORIGINS, allow_methods=["GET"], allow_headers=["*"])
app.include_router(router)


def error(status_code: int, code: str, message: str) -> JSONResponse:
    """The JSON error body every failed request returns."""
    return JSONResponse(status_code=status_code, content={"error": {"code": code, "message": message}})


@app.exception_handler(ApiError)
async def api_error(_: Request, exc: ApiError):
    return error(exc.status_code, exc.code, exc.message)


@app.exception_handler(RequestValidationError)
async def invalid_parameter(_: Request, exc: RequestValidationError):
    first = exc.errors()[0]
    return error(422, "invalid_parameter", f"{'.'.join(str(p) for p in first['loc'])}: {first['msg']}")


@app.exception_handler(StarletteHTTPException)
async def http_error(_: Request, exc: StarletteHTTPException):
    codes = {404: "not_found", 405: "method_not_allowed"}
    return error(exc.status_code, codes.get(exc.status_code, "http_error"), str(exc.detail))
