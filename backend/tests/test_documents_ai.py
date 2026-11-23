from datetime import UTC, datetime

from app.ai.chunking import chunk_pages, normalize_text
from app.schemas.ai import (
    ExtractedAssignment,
    ExtractedCategory,
    GeneratedCard,
    GeneratedDeck,
    GeneratedQuestion,
    GeneratedQuiz,
    SyllabusExtraction,
)
from app.services import srs
from app.services.study import validate_question

NOTES = (
    "Lecture 7: Shortest paths.\n\n"
    "Dijkstra's algorithm computes single-source shortest paths in graphs with non-negative edge weights. "
    "It uses a priority queue and greedily settles the closest unsettled vertex.\n\n"
    "A* search extends Dijkstra with an admissible heuristic that estimates remaining distance to the goal, "
    "which focuses exploration toward the target.\n\n"
    "Bellman-Ford handles negative edge weights and detects negative cycles in O(VE) time."
)


def _upload(client, auth, course_id, data: bytes, name="notes.txt", **form):
    return client.post(
        f"/courses/{course_id}/documents",
        files={"file": (name, data, "application/octet-stream")},
        data=form,
        headers=auth,
    )


# ---------- chunking ----------
def test_normalize_and_chunk():
    assert normalize_text("a  b\n\n\n\nc") == "a b\n\nc"
    pages = ["para one. " * 50, "para two. " * 50]
    chunks = chunk_pages(pages, size=300, overlap=60)
    assert len(chunks) > 2
    assert all(len(c.content) <= 300 for c in chunks)
    assert chunks[0].metadata["page_start"] == 1
    assert chunks[-1].metadata["page_end"] == 2
    assert [c.index for c in chunks] == list(range(len(chunks)))


def test_short_text_single_chunk():
    chunks = chunk_pages(["Hello world, this is short."], size=3000, overlap=400)
    assert len(chunks) == 1


# ---------- upload + processing ----------
def test_upload_text_processes(client, auth, course):
    r = _upload(client, auth, course["id"], NOTES.encode(), title="Lecture 7", type="notes")
    assert r.status_code == 201, r.text
    doc = r.json()
    status = client.get(f"/documents/{doc['id']}/status", headers=auth).json()
    assert status["processing_status"] == "completed", status
    detail = client.get(f"/documents/{doc['id']}", headers=auth).json()
    assert detail["chunk_count"] >= 1
    assert "Dijkstra" in detail["preview_text"]


def test_upload_rejects_binary_and_empty(client, auth, course):
    assert _upload(client, auth, course["id"], b"\x89PNG\r\n\x1a\n\x00\x00\xff\xfe", name="x.png").status_code == 400
    assert _upload(client, auth, course["id"], b"", name="x.txt").status_code == 400


def test_fake_pdf_marked_failed(client, auth, course):
    r = _upload(client, auth, course["id"], b"%PDF-1.4 this is not really a pdf", name="bad.pdf")
    assert r.status_code == 201
    status = client.get(f"/documents/{r.json()['id']}/status", headers=auth).json()
    assert status["processing_status"] == "failed"


def test_document_access_control(client, auth, other_auth, course):
    doc = _upload(client, auth, course["id"], NOTES.encode()).json()
    assert client.get(f"/documents/{doc['id']}", headers=other_auth).status_code == 404
    assert _upload(client, other_auth, course["id"], NOTES.encode()).status_code == 404


# ---------- retrieval + chat ----------
def test_search_is_scoped_to_user(client, auth, other_auth, course):
    _upload(client, auth, course["id"], NOTES.encode())
    hits = client.get("/ai/search", params={"q": "Dijkstra priority queue"}, headers=auth).json()
    assert hits and "Dijkstra" in hits[0]["content"]
    assert client.get("/ai/search", params={"q": "Dijkstra priority queue"}, headers=other_auth).json() == []


def test_chat_with_citations(client, auth, course, fake_llm):
    _upload(client, auth, course["id"], NOTES.encode(), title="Lecture 7")
    fake_llm.reply = "Dijkstra needs non-negative weights [1]. A bogus cite [9] is dropped."
    r = client.post("/ai/chat", json={"message": "How does Dijkstra's algorithm work?", "course_id": course["id"]}, headers=auth)
    assert r.status_code == 200, r.text
    body = r.json()
    msg = body["message"]
    assert "[9]" not in msg["content"]
    assert len(msg["citation_json"]) == 1
    assert msg["citation_json"][0]["document_title"] == "Lecture 7"
    # document text is wrapped as untrusted sources in the prompt
    prompt = fake_llm.calls[-1]["messages"][-1]["content"]
    assert "<sources>" in prompt and "<academic_data>" in prompt

    sid = body["session"]["id"]
    msgs = client.get(f"/ai/chat-sessions/{sid}/messages", headers=auth).json()
    assert [m["role"] for m in msgs] == ["user", "assistant"]


def test_chat_session_private(client, auth, other_auth, course, fake_llm):
    sid = client.post("/ai/chat", json={"message": "hi"}, headers=auth).json()["session"]["id"]
    assert client.get(f"/ai/chat-sessions/{sid}/messages", headers=other_auth).status_code == 404
    r = client.post("/ai/chat", json={"message": "hi", "session_id": sid}, headers=other_auth)
    assert r.status_code == 404


def test_chat_provider_failure_returns_503(client, auth, fake_llm):
    fake_llm.fail = True
    r = client.post("/ai/chat", json={"message": "hello"}, headers=auth)
    assert r.status_code == 503


# ---------- syllabus ----------
def test_syllabus_parse_and_confirm(client, auth, course, fake_llm):
    client.patch(f"/courses/{course['id']}", json={"term_start": "2026-08-24", "term_end": "2026-12-18"}, headers=auth)
    doc = _upload(client, auth, course["id"], ("Syllabus COMP 4030. " * 20).encode(), type="syllabus").json()
    fake_llm.structured_responses[SyllabusExtraction] = SyllabusExtraction(
        course_name="Algorithms", course_code="COMP 4030", instructor="Dr. Chen", semester="Fall 2026",
        grading_categories=[ExtractedCategory(name="Homework", weight_percent=40), ExtractedCategory(name="Exams", weight_percent=60)],
        assignments=[
            ExtractedAssignment(title="HW1", kind="homework", due_date="2026-09-10", date_note=None, category_name="Homework"),
            ExtractedAssignment(title="Midterm", kind="exam", due_date="2026-10-15T14:00", date_note=None, category_name="Exams"),
            ExtractedAssignment(title="Project", kind="project", due_date=None, date_note="Week 12", category_name=None),
            ExtractedAssignment(title="Weird", kind="other", due_date="sometime soon", date_note=None, category_name=None),
        ],
        policies=["Late work loses 10% per day."],
    )
    p = client.post("/ai/parse-syllabus", json={"document_id": doc["id"], "timezone": "America/Chicago"}, headers=auth)
    assert p.status_code == 200, p.text
    prop = p.json()
    by_title = {a["title"]: a for a in prop["assignments"]}
    assert by_title["HW1"]["due_date"].startswith("2026-09-10T23:59")
    assert by_title["Midterm"]["priority"] == "high"
    assert by_title["Project"]["due_date"] is None and by_title["Project"]["warnings"]
    assert by_title["Weird"]["due_date"] is None and by_title["Weird"]["warnings"]  # never guessed
    assert prop["weights_total"] == "100.00"

    body = {
        "document_id": doc["id"],
        "instructor": prop["instructor"],
        "categories": [{"name": c["name"], "weight_percent": c["weight_percent"]} for c in prop["categories"]],
        "assignments": [
            {"title": a["title"], "due_date": a["due_date"], "priority": a["priority"], "category_name": a["category_name"]}
            for a in prop["assignments"]
        ],
    }
    c = client.post("/ai/parse-syllabus/confirm", json=body, headers=auth).json()
    assert c == {"created_assignments": 4, "skipped_duplicates": 0, "created_categories": 2}
    again = client.post("/ai/parse-syllabus/confirm", json=body, headers=auth).json()
    assert again["created_assignments"] == 0 and again["skipped_duplicates"] == 4


# ---------- quizzes + flashcards ----------
def test_validate_question():
    mc = GeneratedQuestion(question_text="Q?", question_type="multiple_choice", options=["a", "b", "c", "d"], correct_answer="B", explanation="x")
    assert validate_question(mc).correct_answer == "b"
    bad = mc.model_copy(update={"correct_answer": "z"})
    assert validate_question(bad) is None
    tf = GeneratedQuestion(question_text="Q?", question_type="true_false", options=[], correct_answer="true", explanation="x")
    assert validate_question(tf).options == ["True", "False"]


def test_generate_quiz_and_deck(client, auth, course, fake_llm):
    _upload(client, auth, course["id"], (NOTES + "\n\n") .encode() * 2)
    fake_llm.structured_responses[GeneratedQuiz] = GeneratedQuiz(
        title="Shortest paths",
        questions=[
            GeneratedQuestion(question_text="Dijkstra handles negative weights.", question_type="true_false", options=["True", "False"], correct_answer="False", explanation="Needs non-negative."),
            GeneratedQuestion(question_text="Invalid", question_type="multiple_choice", options=["a", "b"], correct_answer="c", explanation="x"),
        ],
    )
    r = client.post("/ai/generate-quiz", json={"course_id": course["id"], "count": 5}, headers=auth)
    assert r.status_code == 201, r.text
    assert len(r.json()["questions"]) == 1  # invalid question filtered out

    fake_llm.structured_responses[GeneratedDeck] = GeneratedDeck(
        title="Graphs", cards=[GeneratedCard(front="Dijkstra?", back="SSSP, non-negative weights"), GeneratedCard(front="dijkstra?", back="dup")]
    )
    d = client.post("/ai/generate-flashcards", json={"course_id": course["id"], "count": 5}, headers=auth)
    assert d.status_code == 201, d.text
    assert d.json()["card_count"] == 1


def test_generate_without_material(client, auth, course, fake_llm):
    r = client.post("/ai/generate-quiz", json={"course_id": course["id"]}, headers=auth)
    assert r.status_code == 400


def test_flashcard_review_flow(client, auth, course):
    deck = client.post("/decks", json={"course_id": course["id"], "title": "Bio"}, headers=auth).json()
    card = client.post(f"/decks/{deck['id']}/cards", json={"front_text": "Define genetic drift.", "back_text": "Random allele frequency changes"}, headers=auth).json()
    q = client.get(f"/decks/{deck['id']}/review", headers=auth).json()
    assert len(q["due"]) == 1 and set(q["previews"][card["id"]]) == {"again", "hard", "good", "easy"}
    r = client.post(f"/flashcards/{card['id']}/review", json={"rating": "easy"}, headers=auth).json()
    assert r["interval_days"] == 4
    assert client.get(f"/decks/{deck['id']}/review", headers=auth).json()["due"] == []


def test_srs_schedule():
    now = datetime.now(UTC)
    s = srs.CardState(2.5, 0, 0)
    s1, due = srs.schedule(s, "again", now)
    assert (due - now).total_seconds() == 60 and s1.ease < 2.5
    s2, _ = srs.schedule(srs.CardState(2.5, 0, 0), "good", now)
    s3, due3 = srs.schedule(s2, "good", now)
    assert s3.interval_days == 1
    s4, _ = srs.schedule(s3, "good", now)
    assert s4.interval_days == 2.5
