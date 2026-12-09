"""Pydantic models for API contract v0.2."""

from pydantic import BaseModel, Field, field_validator


class RetainedChunk(BaseModel):
    chunk_id: str
    rule_id: str
    section: str
    text: str
    score: float


class DroppedChunk(BaseModel):
    chunk_id: str
    rule_id: str
    score: float
    reason: str


class Claim(BaseModel):
    claim_id: str
    text: str
    status: str
    support_score: float | None = None
    source_chunk_ids: list[str]


class Calibration(BaseModel):
    q_hat: float
    alpha: float = Field(gt=0, lt=1)
    n_calibration: int = Field(ge=0)
    corpus_version: str


class AskRequest(BaseModel):
    question: str
    coverage_alpha: float = Field(default=0.1, gt=0, lt=1)


class AskResponse(BaseModel):
    answer: str
    cited_rule_ids: list[str]
    abstained: bool
    abstain_reason: str | None
    confidence: float | None
    coverage_alpha: float
    retained_chunks: list[RetainedChunk]
    dropped_chunks: list[DroppedChunk] = Field(max_length=20)
    claims: list[Claim]
    calibration: Calibration

    @field_validator("dropped_chunks", mode="before")
    @classmethod
    def cap_dropped_chunks(cls, value: object) -> object:
        if isinstance(value, (list, tuple)):
            return value[:20]
        return value


class EvalRequest(BaseModel):
    questions: list[str]
    coverage_alpha: float = Field(default=0.1, gt=0, lt=1)


class EvalResponse(AskResponse):
    """Evaluation result envelope uses the same evidence contract as /ask."""


class ErrorResponse(BaseModel):
    detail: str
