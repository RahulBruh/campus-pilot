# CampusPilot

College productivity app with an AI study assistant: courses, class schedule, assignments, weighted grades,
document library with RAG chat (cited answers), AI syllabus import, AI quizzes, and spaced-repetition flashcards.
An MCP server exposes the same data to AI assistants.

**Stack:** FastAPI · SQLAlchemy 2 · Alembic · PostgreSQL + pgvector · local fastembed embeddings (bge-small, 384-d) ·
Anthropic Claude or OpenAI · React 19 + TypeScript + Vite + Tailwind v4 + TanStack Query.

## Run locally

Requirements: Docker Desktop, Node 20+.

```bash
cp .env.example .env            # add ANTHROPIC_API_KEY or OPENAI_API_KEY for AI features
docker compose up -d            # Postgres (host port 5433) + API on :8000 (runs migrations on start)
docker compose run --rm api python -m app.seed   # optional demo data

cd frontend && npm install && npm run dev        # http://localhost:5173
```

Demo login (after seeding): `rahul@campuspilot.dev` / `campuspilot`.
API docs: http://localhost:8000/docs

> The backend runs in Docker on purpose. On this machine, Windows Application Control blocks the unsigned native
> extensions that Python packages ship (SQLAlchemy, pydantic-core, onnxruntime), so a host virtualenv can't import them.

Without an LLM key, everything except chat, syllabus parsing, and quiz/flashcard generation works.
Uploads, indexing, and semantic search use the local embedding model and need no key.

## Hosted demo

The public demo runs on Vercel as two services (`vercel.json`): the Vite build, and the API as a container
(`backend/Dockerfile.vercel`) behind `/api`, with Neon Postgres + pgvector. The container is stateless, so it sets
`STORAGE_BACKEND=db` (uploads stored in Postgres) and `INGEST_INLINE=true` (documents indexed inside the request).

- `POST /auth/demo` (enabled by `DEMO_ENABLED=true`) creates a private sandbox account filled with the seed data.
  Sandbox accounts are deleted after `DEMO_ACCOUNT_TTL_HOURS` (24). `/demo` in the frontend starts one directly.
- AI requests are capped: `DEMO_AI_CALLS_PER_USER` (15) per sandbox and `AI_CALLS_PER_DAY` (300) across all users.
- Migrations run from a workstation: `docker compose run --rm -e DATABASE_URL=<neon url> api alembic upgrade head`.

## Tests

```bash
docker compose run --rm api pytest -q
```

Tests run against the `campuspilot_test` database, roll back each test's transaction, and replace the LLM and
embedder with deterministic fakes, so they are free and offline.

## Layout

```
backend/app/
  models/      SQLAlchemy models (ERD + course_meetings)
  schemas/     Pydantic request/response models
  routers/     HTTP layer: auth, courses, assignments, grades, today, documents, ai, study
  services/    access (ownership-scoped lookups), planning, grades, documents (ingest), retrieval,
               rag, syllabus, study, srs
  ai/          llm_client (Anthropic or OpenAI), embeddings, chunking, prompts
  mcp/server.py  read-only MCP tools
  seed.py
backend/alembic/  migrations
frontend/src/  pages (Today, Planner, Courses, Course detail, Library, Study, Deck review, Quiz, Chat)
```

## Design notes

- **Authorization in SQL.** Every lookup joins through `courses.user_id`. Other users' resources return 404.
  Retrieval filters chunks by owner inside the vector query, not in the prompt.
- **Structured data vs RAG.** Deadlines and grades come from the database and go to the model as
  `<academic_data>`. Document text goes in as untrusted `<sources>`. The model cites `[n]`. The server
  drops citations that don't point at a retrieved chunk and stores the citation snippets and scores.
- **Grades** use `Decimal`. Ungraded work is excluded rather than counted as zero. The grade category lives on
  the assignment, and the API checks that it belongs to the same course.
- **Syllabus import** is propose → review → confirm. Ambiguous or unparseable dates become `null` with a
  warning and are never guessed. Re-imports dedupe on title + due date (UTC).
- **Documents:** the server checks magic bytes (PDF/UTF-8 text), enforces a 20 MB cap, and stores files under
  random names. A background task extracts → chunks (page-aware) → embeds → indexes into an HNSW cosine index.
  Failed documents are marked `failed` and are never searchable.
- **Flashcards** use SM-2-style scheduling for Again/Hard/Good/Easy.
- **LLM calls** go to Claude (`claude-opus-5-5`, with server-side refusal fallbacks) or OpenAI (`gpt-5-mini`),
  whichever key is set; `LLM_PROVIDER` picks one when both are. `ANTHROPIC_MODEL` / `OPENAI_MODEL` change the model.
  OpenAI structured outputs use strict JSON schemas, checked against every generation schema in the tests.

## MCP server

Get a token from `POST /auth/login`, then point your MCP client at:

```bash
docker compose run --rm -T -e CAMPUSPILOT_TOKEN=<token> api python -m app.mcp.server
```

Tools (read-only): `list_courses`, `get_upcoming_assignments`, `get_course_assignments`,
`search_course_documents`, `get_course_grade_summary`, `get_study_materials`.
