from fastapi.testclient import TestClient

from api.app import _cors_origins, app
from api.models import AskResponse

client = TestClient(app)


def test_ask_stub_returns_501_json_error() -> None:
    response = client.post("/ask", json={"question": "What is required?", "coverage_alpha": 0.1})

    assert response.status_code == 501
    assert response.json() == {"detail": "Not implemented"}


def test_eval_stub_returns_501_json_error() -> None:
    response = client.post(
        "/eval", json={"questions": ["What is required?"], "coverage_alpha": 0.1}
    )

    assert response.status_code == 501
    assert response.json() == {"detail": "Not implemented"}


def test_dropped_chunks_are_capped_at_twenty() -> None:
    response = AskResponse.model_validate(
        {
            "answer": "Answer",
            "cited_rule_ids": [],
            "abstained": False,
            "abstain_reason": None,
            "confidence": 0.9,
            "coverage_alpha": 0.1,
            "retained_chunks": [],
            "dropped_chunks": [
                {"chunk_id": f"c-{index}", "rule_id": "T.1", "score": 0.1, "reason": "low"}
                for index in range(25)
            ],
            "claims": [],
            "calibration": {
                "q_hat": 0.5,
                "alpha": 0.1,
                "n_calibration": 10,
                "corpus_version": "fs-2026-v1.1",
            },
        }
    )

    assert len(response.dropped_chunks) == 20
    assert response.dropped_chunks[-1].chunk_id == "c-19"


def test_response_model_uses_v02_fields() -> None:
    properties = AskResponse.model_json_schema()["properties"]

    assert "dropped_claims" not in properties
    assert {
        "abstain_reason",
        "retained_chunks",
        "dropped_chunks",
        "claims",
        "calibration",
    } <= properties.keys()
    assert properties["dropped_chunks"]["maxItems"] == 20


def test_default_cors_origin_is_allowed() -> None:
    response = client.options(
        "/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_cors_origins_can_be_configured(monkeypatch) -> None:
    monkeypatch.setenv("CORS_ORIGINS", "https://example.test, http://localhost:9000")

    assert _cors_origins() == ["https://example.test", "http://localhost:9000"]
