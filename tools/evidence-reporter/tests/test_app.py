import os

from fastapi.testclient import TestClient

os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")

import app as reporter  # noqa: E402

client = TestClient(reporter.app)


def test_healthz():
    assert client.get("/healthz").json() == {"status": "ok"}


def test_summarize_counts_all_statuses():
    checks = [
        {"status": "pass"},
        {"status": "pass"},
        {"status": "fail"},
        {"status": "error"},
    ]
    assert reporter.summarize(checks) == {"pass": 2, "fail": 1, "error": 1}


def test_report_requires_token(monkeypatch):
    monkeypatch.setattr(reporter, "REPORTER_TOKEN", "secret")
    monkeypatch.setattr(reporter, "build_report", lambda: {"summary": {"pass": 1}})
    assert client.get("/report").status_code == 401
    assert client.get("/report", headers={"X-Reporter-Token": "secret"}).status_code == 200


def test_report_without_token_configured(monkeypatch):
    monkeypatch.setattr(reporter, "REPORTER_TOKEN", "")
    monkeypatch.setattr(reporter, "build_report", lambda: {"summary": {"pass": 0}})
    response = client.get("/report")
    assert response.status_code == 200
    assert response.json()["summary"]["pass"] == 0
