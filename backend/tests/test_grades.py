from decimal import Decimal

from app.services import grades as g


def test_summarize_excludes_ungraded_categories():
    cats = [
        g.CategoryInput("hw", "Homework", Decimal(20), [(Decimal(18), Decimal(20)), (Decimal(9), Decimal(10))]),
        g.CategoryInput("mid", "Midterm", Decimal(40), [(Decimal(80), Decimal(100))]),
        g.CategoryInput("fin", "Final", Decimal(40), []),
    ]
    results, current, graded_weight, total = g.summarize(cats)
    assert total == 100
    assert graded_weight == 60
    assert results[0].average_percent == Decimal("90.00")
    # (90*20 + 80*40) / 60 = 83.33
    assert current == Decimal("83.33")
    assert g.letter_for(current) == "B"


def test_no_grades_means_no_current():
    _, current, gw, _ = g.summarize([g.CategoryInput("a", "A", Decimal(50), [])])
    assert current is None and gw == 0


def test_required_score():
    needed, ok, _ = g.required_score(Decimal("83.33"), Decimal(60), Decimal(40), Decimal(90))
    # (90*100 - 83.33*60)/40 = 100.005 -> 100.01 -> not achievable
    assert not ok and needed > 100
    needed, ok, _ = g.required_score(Decimal("83.33"), Decimal(60), Decimal(40), Decimal(80))
    assert ok and needed == Decimal("75.01")
    needed, ok, _ = g.required_score(None, Decimal(0), Decimal(40), Decimal(80))
    assert ok and needed == Decimal("80.00")


def test_grade_api_flow(client, auth, course):
    cid = course["id"]
    hw = client.post(f"/courses/{cid}/grade-categories", json={"name": "Homework", "weight_percent": 40}, headers=auth).json()
    ex = client.post(f"/courses/{cid}/grade-categories", json={"name": "Exams", "weight_percent": 60}, headers=auth).json()
    over = client.post(f"/courses/{cid}/grade-categories", json={"name": "Extra", "weight_percent": 1}, headers=auth)
    assert over.status_code == 400

    a1 = client.post(f"/courses/{cid}/assignments", json={"title": "HW1", "grade_category_id": hw["id"]}, headers=auth).json()
    a2 = client.post(f"/courses/{cid}/assignments", json={"title": "Midterm", "grade_category_id": ex["id"]}, headers=auth).json()
    client.post(f"/courses/{cid}/assignments", json={"title": "Final", "grade_category_id": ex["id"]}, headers=auth)

    assert client.post(f"/assignments/{a1['id']}/grade", json={"score_earned": 45, "score_possible": 50}, headers=auth).status_code == 200
    assert client.post(f"/assignments/{a2['id']}/grade", json={"score_earned": 70, "score_possible": 100}, headers=auth).status_code == 200
    # replacing keeps a single grade
    client.post(f"/assignments/{a2['id']}/grade", json={"score_earned": 75, "score_possible": 100}, headers=auth)

    s = client.get(f"/courses/{cid}/grade-summary", headers=auth).json()
    assert s["scheme_complete"] is True
    # (90*40 + 75*60)/100 = 81.00 ; ungraded Final is not counted as zero
    assert Decimal(s["current_percent"]) == Decimal("81.00")

    bad = client.post(f"/assignments/{a1['id']}/grade", json={"score_earned": 5, "score_possible": 0}, headers=auth)
    assert bad.status_code == 422

    r = client.post(f"/courses/{cid}/required-score", json={"target_percent": 85, "item_weight_percent": 30}, headers=auth)
    assert r.status_code == 200


def test_grade_access_control(client, auth, other_auth, course):
    a = client.post(f"/courses/{course['id']}/assignments", json={"title": "HW1"}, headers=auth).json()
    r = client.post(f"/assignments/{a['id']}/grade", json={"score_earned": 1, "score_possible": 2}, headers=other_auth)
    assert r.status_code == 404
    assert client.get(f"/courses/{course['id']}/grade-summary", headers=other_auth).status_code == 404
