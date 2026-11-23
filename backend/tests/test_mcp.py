from contextlib import contextmanager

import pytest
from fastapi import HTTPException

from app.mcp import server as mcp_server
from tests.conftest import register


@pytest.fixture
def mcp_db(db, monkeypatch):
    @contextmanager
    def session():
        yield db

    monkeypatch.setattr(mcp_server, "SessionLocal", session)


def test_mcp_tools_scoped_to_token(client, auth, course, mcp_db, monkeypatch):
    client.post(f"/courses/{course['id']}/assignments", json={"title": "HW1", "due_date": "2099-01-01T00:00:00Z"}, headers=auth)
    monkeypatch.setenv("CAMPUSPILOT_TOKEN", auth["Authorization"].split()[1])
    assert [c["code"] for c in mcp_server.list_courses()] == ["COMP 4030"]
    assert [a["title"] for a in mcp_server.get_course_assignments(course["id"])] == ["HW1"]
    assert mcp_server.get_course_grade_summary(course["id"])["current_percent"] is None

    other = register(client, email="eve@example.com")
    monkeypatch.setenv("CAMPUSPILOT_TOKEN", other["Authorization"].split()[1])
    assert mcp_server.list_courses() == []
    with pytest.raises(HTTPException):
        mcp_server.get_course_assignments(course["id"])


def test_mcp_requires_token(mcp_db, monkeypatch):
    monkeypatch.setenv("CAMPUSPILOT_TOKEN", "bogus")
    with pytest.raises(PermissionError):
        mcp_server.list_courses()
