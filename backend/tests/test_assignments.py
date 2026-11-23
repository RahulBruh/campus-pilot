from datetime import UTC, datetime, timedelta


def _create(client, auth, course_id, **kw):
    body = {"title": "Dynamic Programming Homework", "priority": "high", **kw}
    return client.post(f"/courses/{course_id}/assignments", json=body, headers=auth)


def test_create_assignment(client, auth, course):
    r = _create(client, auth, course["id"], due_date="2026-12-01T23:59:00-06:00", description="Problems 1-8")
    assert r.status_code == 201, r.text
    a = r.json()
    assert a["completed"] is False
    assert a["priority"] == "high"
    assert a["course_id"] == course["id"]


def test_validation(client, auth, course):
    assert _create(client, auth, course["id"], title="   ").status_code == 422
    assert _create(client, auth, course["id"], priority="urgent").status_code == 422
    # naive datetime rejected
    assert _create(client, auth, course["id"], due_date="2026-12-01T23:59:00").status_code == 422


def test_cannot_create_in_other_users_course(client, auth, other_auth, course):
    assert _create(client, other_auth, course["id"]).status_code == 404


def test_list_pagination_and_filter(client, auth, course):
    for i in range(5):
        _create(client, auth, course["id"], title=f"HW {i}", due_date=f"2026-12-0{i + 1}T10:00:00Z")
    page = client.get(f"/courses/{course['id']}/assignments?limit=2&offset=0", headers=auth).json()
    assert page["total"] == 5
    assert [x["title"] for x in page["items"]] == ["HW 0", "HW 1"]
    page2 = client.get(f"/courses/{course['id']}/assignments?limit=2&offset=4", headers=auth).json()
    assert [x["title"] for x in page2["items"]] == ["HW 4"]


def test_complete_and_delete(client, auth, other_auth, course):
    a = _create(client, auth, course["id"]).json()
    assert client.patch(f"/assignments/{a['id']}", json={"completed": True}, headers=other_auth).status_code == 404
    r = client.patch(f"/assignments/{a['id']}", json={"completed": True}, headers=auth)
    assert r.json()["completed"] is True
    done = client.get(f"/courses/{course['id']}/assignments?completed=true", headers=auth).json()
    assert done["total"] == 1
    assert client.delete(f"/assignments/{a['id']}", headers=auth).status_code == 204
    assert client.get(f"/assignments/{a['id']}", headers=auth).status_code == 404


def test_upcoming_sorted_and_overdue(client, auth, course):
    now = datetime.now(UTC)
    _create(client, auth, course["id"], title="Later", due_date=(now + timedelta(days=5)).isoformat())
    _create(client, auth, course["id"], title="Soon", due_date=(now + timedelta(days=1)).isoformat())
    _create(client, auth, course["id"], title="Late", due_date=(now - timedelta(days=1)).isoformat())
    _create(client, auth, course["id"], title="Far", due_date=(now + timedelta(days=60)).isoformat())
    titles = [a["title"] for a in client.get("/assignments/upcoming?days=14", headers=auth).json()]
    assert titles == ["Late", "Soon", "Later"]


def test_category_must_match_course(client, auth, course):
    other = client.post("/courses", json={"name": "Lin Alg", "code": "MATH 3242", "semester": "Fall 2026"}, headers=auth).json()
    cat = client.post(
        f"/courses/{other['id']}/grade-categories", json={"name": "Homework", "weight_percent": 20}, headers=auth
    ).json()
    assert _create(client, auth, course["id"], grade_category_id=cat["id"]).status_code == 400
