"""Minimal API contract stub; endpoint behavior is intentionally unimplemented."""
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="CertiSpec RAG API", version="0.1.0")


class AskRequest(BaseModel):
    question: str
    coverage_alpha: float = 0.1


class AskResponse(BaseModel):
    answer: str
    cited_rule_ids: list[str]
    retained_chunks: list[str]
    dropped_claims: list[str]
    abstained: bool
    confidence: float | None
    coverage_alpha: float


class EvalRequest(BaseModel):
    questions: list[str]
    coverage_alpha: float = 0.1


class EvalResponse(BaseModel):
    answer: str
    cited_rule_ids: list[str]
    retained_chunks: list[str]
    dropped_claims: list[str]
    abstained: bool
    confidence: float | None
    coverage_alpha: float


@app.post("/ask", response_model=AskResponse)
def ask(_request: AskRequest) -> AskResponse:
    """Placeholder endpoint; implementation is intentionally omitted."""
    raise NotImplementedError


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/eval", response_model=EvalResponse)
def evaluate(_request: EvalRequest) -> EvalResponse:
    """Placeholder endpoint; implementation is intentionally omitted."""
    raise NotImplementedError
