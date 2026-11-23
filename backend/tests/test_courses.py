def test_create_and_list_course(client, auth, course):
    assert course["code"] == "COMP 4030"
    assert course["color"].startswith("#")
    r = client.get("/courses", headers=auth)
    assert r.status_code == 200
    assert [c["id"] for c in r.json()] == [course["id"]]


def test_empty_course_list(client, auth):
    assert client.get("/courses", headers=auth).json() == []


def test_blank_fields_rejected(client, auth):
    r = client.post("/courses", json={"name": "  ", "code": "X", "semester": "Fall"}, headers=auth)
    assert r.status_code == 422
    r = client.post("/courses", json={"name": "Algo", "code": "", "semester": "Fall"}, headers=auth)
    assert r.status_code == 422


def test_update_and_delete_course(client, auth, course):
    r = client.patch(f"/courses/{course['id']}", json={"instructor": "Dr. Kim", "credits": 4}, headers=auth)
    assert r.status_code == 200
    assert r.json()["instructor"] == "Dr. Kim"
    assert client.delete(f"/courses/{course['id']}", headers=auth).status_code == 204
    assert client.get(f"/courses/{course['id']}", headers=auth).status_code == 404


def test_other_user_cannot_see_course(client, auth, other_auth, course):
    assert client.get(f"/courses/{course['id']}", headers=other_auth).status_code == 404
    assert client.patch(f"/courses/{course['id']}", json={"name": "x"}, headers=other_auth).status_code == 404
    assert client.delete(f"/courses/{course['id']}", headers=other_auth).status_code == 404
    assert client.get("/courses", headers=other_auth).json() == []


def test_meetings(client, auth, course):
    r = client.post(
        f"/courses/{course['id']}/meetings",
        json={"day_of_week": 1, "start_time": "16:00", "end_time": "17:15", "location": "Science Hall 110"},
        headers=auth,
    )
    assert r.status_code == 201, r.text
    bad = client.post(
        f"/courses/{course['id']}/meetings",
        json={"day_of_week": 1, "start_time": "17:00", "end_time": "16:00"},
        headers=auth,
    )
    assert bad.status_code == 422
    got = client.get(f"/courses/{course['id']}", headers=auth).json()
    assert len(got["meetings"]) == 1
