from fastapi.testclient import TestClient

from api.app import app


def test_ask_stub_returns_documented_not_implemented_error() -> None:
    response = TestClient(app).post(
        "/ask", json={"question": "What is required?", "coverage_alpha": 0.1}
    )

    assert response.status_code == 501
    assert response.json() == {"detail": "Not implemented"}


def test_eval_stub_returns_documented_not_implemented_error() -> None:
    response = TestClient(app).post(
        "/eval", json={"questions": ["What is required?"], "coverage_alpha": 0.1}
    )

    assert response.status_code == 501
    assert response.json() == {"detail": "Not implemented"}
