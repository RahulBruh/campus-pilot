import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers import ai, assignments, auth, courses, documents, grades, study, today

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

app = FastAPI(
    title="CampusPilot API",
    version="0.1.0",
    description="College productivity + AI study assistant backend.",
    root_path=get_settings().root_path,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origin_list,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.get("/health", tags=["meta"])
def health() -> dict:
    return {"status": "ok"}


for r in (auth, courses, assignments, grades, today, documents, ai, study):
    app.include_router(r.router)
