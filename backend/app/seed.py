"""Seed a demo account with realistic data.

    docker compose run --rm api python -m app.seed            # create if missing
    docker compose run --rm api python -m app.seed --reset    # delete and recreate the demo user

Login: rahul@campuspilot.dev / campuspilot
"""

import sys
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import select

from app.database import SessionLocal
from app.models import (
    Assignment,
    Course,
    CourseMeeting,
    Document,
    Flashcard,
    FlashcardDeck,
    Grade,
    GradeCategory,
    User,
)
from app.security import hash_password
from app.services import documents as doc_service

EMAIL = "rahul@campuspilot.dev"
PASSWORD = "campuspilot"

NOTES = """COMP 4030 — Lecture 7: Shortest Paths

Dijkstra's algorithm
Dijkstra's algorithm solves the single-source shortest path problem on graphs whose edge weights are all non-negative. It keeps a priority queue of vertices keyed by tentative distance. At each step it extracts the vertex with the smallest tentative distance, marks it settled, and relaxes every outgoing edge. With a binary heap the running time is O((V + E) log V). Dijkstra fails with negative edge weights because a settled vertex could later be reached more cheaply.

A* search
A* search extends Dijkstra's algorithm with a heuristic h(v) that estimates the remaining distance from v to the goal. The priority of a vertex becomes g(v) + h(v), where g(v) is the known distance from the source. If the heuristic is admissible (never overestimates) A* returns an optimal path, and if it is also consistent no vertex needs to be re-opened. A good heuristic focuses exploration toward the goal, so A* usually expands far fewer vertices than Dijkstra. With h(v) = 0, A* is exactly Dijkstra.

Bellman-Ford
Bellman-Ford handles negative edge weights. It relaxes every edge V - 1 times, giving O(VE) time. A further pass that still improves some distance proves the graph contains a negative-weight cycle reachable from the source.

Exam note
The midterm covers greedy algorithms, divide and conquer, and shortest paths (Dijkstra, Bellman-Ford, A*). You may bring one handwritten page of notes.
"""

SYLLABUS = """COMP 4030 Design and Analysis of Algorithms — Fall 2026
Instructor: Dr. Marcus Chen. Office hours Tuesdays 2-4pm.

Grading: Homework 25%, Quizzes 15%, Midterm 25%, Final Exam 35%.

Late policy: Homework submitted late loses 10% per day, up to three days. After three days it receives no credit.
Attendance is expected but not graded. Extra credit is not offered.

Schedule
Homework 1 (asymptotics) due September 10, 2026.
Homework 2 (divide and conquer) due September 24, 2026.
Quiz 1 on October 1, 2026.
Midterm exam October 15, 2026 at 2:00pm.
Homework 3 (dynamic programming) due November 5, 2026.
Final project proposal due "Week 12".
Final exam December 14, 2026 at 9:00am.
"""


def run(reset: bool) -> None:
    db = SessionLocal()
    try:
        user = db.scalar(select(User).where(User.email == EMAIL))
        if user and reset:
            for d in db.scalars(select(Document).where(Document.uploaded_by == user.id)):
                doc_service.delete_file(d.file_url)
            db.delete(user)
            db.commit()
            user = None
        if user:
            print(f"Demo user exists: {EMAIL} / {PASSWORD} (use --reset to recreate)")
            return

        user = User(name="Rahul", email=EMAIL, password_hash=hash_password(PASSWORD))
        db.add(user)
        db.flush()

        today = date.today()
        term_start = today - timedelta(weeks=10, days=today.weekday())
        term_end = term_start + timedelta(weeks=16)
        dow = today.weekday()
        now = datetime.now(UTC)

        specs = [
            ("MATH 301", "Calculus III", "Dr. Robert Kim", "#f59e0b", 4, [(0, "09:00", "09:50"), (2, "09:00", "09:50"), (4, "09:00", "09:50")], "Math Building 204"),
            ("ENGL 101", "College Writing", "Prof. Amanda Torres", "#ec4899", 3, [(1, "11:00", "12:15"), (3, "11:00", "12:15")], "Angell Hall 1028"),
            ("PHYS 202", "General Physics II", "Dr. Emily Nakamura", "#8b5cf6", 4, [(dow, "16:00", "17:15"), ((dow + 2) % 7, "16:00", "17:15")], "Science Hall 110"),
            ("CS 301", "Introduction to Computer Organization", "Dr. Sarah Williams", "#10b981", 4, [(1, "13:30", "14:45"), (3, "13:30", "14:45")], "Engineering 1670"),
            ("COMP 4030", "Design and Analysis of Algorithms", "Dr. Marcus Chen", "#6366f1", 3, [(0, "14:00", "15:15"), (2, "14:00", "15:15")], "Engineering 1200"),
        ]
        courses: dict[str, Course] = {}
        for code, name, instr, color, cr, meetings, loc in specs:
            c = Course(
                user_id=user.id, code=code, name=name, instructor=instr, color=color, credits=cr,
                semester="Fall 2026", term_start=term_start, term_end=term_end,
            )
            db.add(c)
            db.flush()
            for d, s, e in meetings:
                db.add(CourseMeeting(course_id=c.id, day_of_week=d, start_time=time.fromisoformat(s), end_time=time.fromisoformat(e), location=loc))
            courses[code] = c

        algo = courses["COMP 4030"]
        cats = {}
        for n, w in [("Homework", 25), ("Quizzes", 15), ("Midterm", 25), ("Final Exam", 35)]:
            gc = GradeCategory(course_id=algo.id, name=n, weight_percent=Decimal(w))
            db.add(gc)
            db.flush()
            cats[n] = gc

        def add(code, title, due_delta_hours, priority="medium", cat=None, completed=False, grade=None, desc=None):
            a = Assignment(
                course_id=courses[code].id, title=title, priority=priority, completed=completed, description=desc,
                due_date=(now + timedelta(hours=due_delta_hours)) if due_delta_hours is not None else None,
                grade_category_id=cats[cat].id if cat else None,
            )
            db.add(a)
            db.flush()
            if grade:
                db.add(Grade(assignment_id=a.id, score_earned=Decimal(grade[0]), score_possible=Decimal(grade[1])))

        add("COMP 4030", "Homework 1: Asymptotics", -24 * 40, cat="Homework", completed=True, grade=(46, 50))
        add("COMP 4030", "Homework 2: Divide and conquer", -24 * 26, cat="Homework", completed=True, grade=(41, 50))
        add("COMP 4030", "Quiz 1", -24 * 20, cat="Quizzes", completed=True, grade=(8, 10))
        add("COMP 4030", "Midterm exam", -24 * 9, "high", cat="Midterm", completed=True, grade=(81, 100))
        add("COMP 4030", "Dynamic Programming Homework", 30, "high", cat="Homework", desc="Complete problems 1 through 8")
        add("COMP 4030", "Final exam", 24 * 28, "high", cat="Final Exam")
        add("PHYS 202", "Problem set 6: Electric fields", -30, "high")
        add("PHYS 202", "Midterm 2 review sheet", 5, "medium")
        add("MATH 301", "WebAssign 7.3: Triple integrals", 8, "medium")
        add("MATH 301", "Exam 2", 24 * 6, "high")
        add("CS 301", "Lab 4: Cache simulator", 24 * 3, "high")
        add("ENGL 101", "Essay draft: Argument analysis", 24 * 4, "medium")
        add("ENGL 101", "Peer review comments", -24 * 2, "low")
        add("CS 301", "Read chapter 6", None, "low")

        for title, text, typ in [("Lecture 7 — Shortest Paths", NOTES, "notes"), ("COMP 4030 Syllabus", SYLLABUS, "syllabus")]:
            data = text.encode()
            doc = Document(
                course_id=algo.id, uploaded_by=user.id, type=typ, title=title, original_filename=f"{title}.txt",
                content_type="text/plain", size_bytes=len(data), file_url=doc_service.save_file(data, "text/plain"),
            )
            db.add(doc)
            db.flush()
            db.commit()
            doc_service.ingest(db, doc)

        deck = FlashcardDeck(course_id=algo.id, title="Graph algorithms")
        db.add(deck)
        db.flush()
        for f, b in [
            ("What problem does Dijkstra's algorithm solve?", "Single-source shortest paths with non-negative edge weights."),
            ("Running time of Dijkstra with a binary heap?", "O((V + E) log V)"),
            ("What makes an A* heuristic admissible?", "It never overestimates the true remaining cost to the goal."),
            ("Which algorithm handles negative edge weights?", "Bellman-Ford, in O(VE) time; it also detects negative cycles."),
            ("A* with h(v) = 0 is equivalent to…", "Dijkstra's algorithm."),
        ]:
            db.add(Flashcard(deck_id=deck.id, front_text=f, back_text=b))
        db.commit()
        print(f"Seeded demo data. Log in with {EMAIL} / {PASSWORD}")
    finally:
        db.close()


if __name__ == "__main__":
    run(reset="--reset" in sys.argv)
