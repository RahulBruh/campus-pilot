import hashlib
import math
import os
import re
import subprocess

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.ai import embeddings, llm_client
from app.ai.llm_client import LLMResult
from app.config import get_settings
from app.database import get_db
from app.main import app
from app.services import documents as doc_service

TEST_URL = get_settings().test_database_url


@pytest.fixture(scope="session")
def engine():
    subprocess.run(
        ["alembic", "upgrade", "head"],
        check=True,
        env={**os.environ, "ALEMBIC_DATABASE_URL": TEST_URL},
        cwd=os.path.dirname(os.path.dirname(__file__)),
    )
    eng = create_engine(TEST_URL)
    yield eng
    eng.dispose()


@pytest.fixture
def db(engine):
    """Each test runs inside a transaction that is rolled back; commits become savepoints."""
    conn = engine.connect()
    trans = conn.begin()
    session = Session(bind=conn, join_transaction_mode="create_savepoint", expire_on_commit=False)
    yield session
    session.close()
    trans.rollback()
    conn.close()


class FakeEmbedder:
    """Deterministic bag-of-words hashing embedder: shared words => higher cosine similarity."""

    model_name = "fake-hash-384"
    dim = 384

    def _vec(self, text: str) -> list[float]:
        v = [0.0] * self.dim
        for w in re.findall(r"[a-z0-9]+", text.lower()):
            if len(w) < 3:
                continue
            h = int(hashlib.md5(w.encode()).hexdigest(), 16)
            v[h % self.dim] += 1.0
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / n for x in v]

    def embed_documents(self, texts):
        return [self._vec(t) for t in texts]

    def embed_query(self, text):
        return self._vec(text)


class FakeLLM:
    def __init__(self):
        self.calls: list[dict] = []
        self.structured_responses: dict[type, object] = {}
        self.reply = "Dijkstra's algorithm finds shortest paths with non-negative weights [1]."
        self.fail = False

    def complete(self, system, messages, max_tokens=4000):
        if self.fail:
            raise llm_client.LLMError("provider down")
        self.calls.append({"system": system, "messages": messages})
        return LLMResult(text=self.reply, usage={"model": "fake", "input_tokens": 1, "output_tokens": 1})

    def structured(self, system, prompt, schema, max_tokens=8000):
        if self.fail:
            raise llm_client.LLMError("provider down")
        self.calls.append({"system": system, "prompt": prompt, "schema": schema})
        return self.structured_responses[schema], {"model": "fake"}


@pytest.fixture
def fake_llm():
    f = FakeLLM()
    llm_client.set_llm_client(f)
    yield f
    llm_client.set_llm_client(None)


@pytest.fixture(autouse=True)
def fake_embedder():
    e = FakeEmbedder()
    embeddings.set_embedder(e)
    yield e
    embeddings.set_embedder(None)


class _NoCloseSession:
    def __init__(self, s):
        self._s = s

    def __getattr__(self, name):
        return getattr(self._s, name)

    def close(self):
        pass


@pytest.fixture
def client(db, tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "storage_dir", str(tmp_path / "storage"))
    monkeypatch.setattr(get_settings(), "retrieval_min_score", 0.0)
    # Background document processing must use the test transaction.
    monkeypatch.setattr(doc_service, "SessionLocal", lambda: _NoCloseSession(db))
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def register(client, email="alice@example.com", name="Alice", password="password123"):
    r = client.post("/auth/register", json={"name": name, "email": email, "password": password})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def auth(client):
    return register(client)


@pytest.fixture
def other_auth(client):
    return register(client, email="bob@example.com", name="Bob")


@pytest.fixture
def course(client, auth):
    r = client.post(
        "/courses",
        json={"name": "Design and Analysis of Algorithms", "code": "COMP 4030", "semester": "Fall 2026"},
        headers=auth,
    )
    assert r.status_code == 201, r.text
    return r.json()
