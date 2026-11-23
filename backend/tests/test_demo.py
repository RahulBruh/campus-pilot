from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, update

from app.config import get_settings
from app.models import AIUsageEvent, Document, StoredFile, User


@pytest.fixture
def demo_on(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "demo_enabled", True)
    monkeypatch.setattr(s, "demo_ai_calls_per_user", 2)
    return s


def _demo(client):
    r = client.post("/auth/demo")
    assert r.status_code == 201, r.text
    body = r.json()
    return {"Authorization": f"Bearer {body['access_token']}"}, body["user"]


def test_demo_disabled_by_default(client):
    assert client.post("/auth/demo").status_code == 404


def test_demo_account_is_seeded_and_isolated(client, demo_on, auth):
    h, user = _demo(client)
    assert user["is_demo"] is True
    courses = client.get("/courses", headers=h).json()
    assert len(courses) == 5
    docs = client.get("/documents", headers=h).json()
    assert {d["processing_status"] for d in docs} == {"completed"}
    assert all(d["chunk_count"] > 0 for d in docs)
    # a second visitor gets their own sandbox; neither sees the other or regular users
    h2, user2 = _demo(client)
    assert user2["id"] != user["id"]
    assert client.get(f"/courses/{courses[0]['id']}", headers=h2).status_code == 404
    assert client.get("/courses", headers=auth).json() == []


def test_demo_ai_cap(client, demo_on, fake_llm):
    h, _ = _demo(client)
    session = client.post("/ai/chat-sessions", json={}, headers=h).json()
    for _ in range(2):
        r = client.post("/ai/chat", json={"session_id": session["id"], "message": "What is Dijkstra?"}, headers=h)
        assert r.status_code == 200, r.text
    r = client.post("/ai/chat", json={"session_id": session["id"], "message": "again"}, headers=h)
    assert r.status_code == 429
    assert len(fake_llm.calls) == 2


def test_global_daily_ai_cap_applies_to_everyone(client, auth, fake_llm, monkeypatch, db):
    monkeypatch.setattr(get_settings(), "ai_calls_per_day", 1)
    session = client.post("/ai/chat-sessions", json={}, headers=auth).json()
    ok = client.post("/ai/chat", json={"session_id": session["id"], "message": "hi"}, headers=auth)
    assert ok.status_code == 200, ok.text
    blocked = client.post("/ai/chat", json={"session_id": session["id"], "message": "hi"}, headers=auth)
    assert blocked.status_code == 429
    assert db.scalar(select(AIUsageEvent.endpoint)) == "/ai/chat"


def test_expired_demo_accounts_are_deleted(client, demo_on, db):
    _, user = _demo(client)
    db.execute(update(User).where(User.id == user["id"]).values(created_at=datetime.now(UTC) - timedelta(hours=25)))
    db.commit()
    _demo(client)
    assert db.get(User, user["id"]) is None
    assert db.scalar(select(Document).where(Document.uploaded_by == user["id"])) is None


def test_db_storage_backend_roundtrip(client, auth, course, monkeypatch, db):
    monkeypatch.setattr(get_settings(), "storage_backend", "db")
    monkeypatch.setattr(get_settings(), "ingest_inline", True)
    text = b"Dijkstra's algorithm computes shortest paths with non-negative edge weights using a heap."
    r = client.post(
        f"/courses/{course['id']}/documents",
        files={"file": ("notes.txt", text, "text/plain")},
        headers=auth,
    )
    assert r.status_code == 201, r.text
    doc = r.json()
    assert doc["processing_status"] == "completed"
    assert db.scalar(select(StoredFile.data)) == text
    f = client.get(f"/documents/{doc['id']}/file", headers=auth)
    assert f.status_code == 200 and f.content == text
    assert client.delete(f"/documents/{doc['id']}", headers=auth).status_code == 204
    assert db.scalar(select(StoredFile)) is None
