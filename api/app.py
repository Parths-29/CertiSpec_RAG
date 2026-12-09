"""Minimal API stub; endpoints are intentionally unimplemented."""

import os

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from api.models import AskRequest, AskResponse, ErrorResponse, EvalRequest, EvalResponse


def _cors_origins() -> list[str]:
    configured = os.getenv("CORS_ORIGINS", "http://localhost:5173")
    return [origin.strip() for origin in configured.split(",") if origin.strip()]


app = FastAPI(title="CertiSpec RAG API", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins(),
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


@app.post(
    "/ask",
    response_model=AskResponse,
    responses={501: {"model": ErrorResponse, "description": "Endpoint is not implemented"}},
)
def ask(_request: AskRequest) -> AskResponse:
    """Placeholder endpoint; implementation is intentionally omitted."""
    raise HTTPException(status_code=501, detail="Not implemented")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post(
    "/eval",
    response_model=EvalResponse,
    responses={501: {"model": ErrorResponse, "description": "Endpoint is not implemented"}},
)
def evaluate(_request: EvalRequest) -> EvalResponse:
    """Placeholder endpoint; implementation is intentionally omitted."""
    raise HTTPException(status_code=501, detail="Not implemented")
