"""Tech KB search (FR-KB-01), live technology insights (Tech Search) and file-to-text extraction (FR-INPUT-02)."""

from typing import Annotated, Literal

from fastapi import APIRouter, File, HTTPException, Query, UploadFile, status
from pydantic import BaseModel

from app.config import settings
from app.db import DbSession
from app.engine import tech_web
from app.engine.health import inspect_file
from app.limits import TechInsightsUser, TechLookupUser, UploadUser
from app.parsing import UnreadableFile, UnsupportedFile, extract_text
from app.request_text import clean_text
from app.schemas import FileTextOut, UtcDatetime
from app.security import CurrentUser

router = APIRouter(prefix="/api", tags=["tools"])


class TechSourceOut(BaseModel):
    name: str
    url: str | None
    ok: bool


class TechPopularityOut(BaseModel):
    questions: int


class TechInsightOut(BaseModel):
    name: str
    category: str
    in_resume_lines: int
    summary: str | None
    url: str | None
    thumbnail: str | None
    popularity: TechPopularityOut | None
    related: list[str]
    related_in_resume: list[str]
    sources: list[TechSourceOut]


class ResumeSourceOut(BaseModel):
    kind: Literal["audit", "resume"]
    title: str
    updated_at: UtcDatetime


class TechInsightsOut(BaseModel):
    resume_source: ResumeSourceOut | None
    technologies: list[TechInsightOut]
    fetched_at: UtcDatetime


class ResumeTechnologiesOut(BaseModel):
    resume_source: ResumeSourceOut | None
    technologies: list[str]


@router.get("/tech/mine", response_model=ResumeTechnologiesOut)
def tech_mine(user: CurrentUser, db: DbSession) -> dict:
    """The technology names Tech Search finds in the user's latest resume, without live facts: no outbound call, so
    no daily quota. A plain def: finding them is CPU work for the threadpool."""
    return tech_web.mine(db, user.id)


@router.get("/tech/insights", response_model=TechInsightsOut)
def tech_insights(user: TechInsightsUser, db: DbSession) -> dict:
    # A plain def runs in the threadpool, so the outbound web calls never block the event loop.
    return tech_web.insights(db, user.id)


@router.get("/tech/lookup", response_model=TechInsightsOut)
def tech_lookup(
    user: TechLookupUser,
    db: DbSession,
    q: Annotated[str, Query(min_length=1, max_length=60)],
) -> dict:
    if not q.strip():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Enter a technology to look up")
    return tech_web.lookup(db, user.id, q)


@router.post("/files/text", response_model=FileTextOut)
def file_text(file: Annotated[UploadFile, File()], _: UploadUser) -> FileTextOut:
    # A plain def runs in the threadpool, so a slow PDF or DOCX parse can't block the event loop.
    data = file.file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        limit_mb = settings.max_upload_bytes // (1024 * 1024)
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, detail=f"File is larger than {limit_mb} MB")
    try:
        text = clean_text(extract_text(file.filename or "", data))
    except UnsupportedFile as exc:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail=str(exc)) from exc
    except UnreadableFile as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    text = text[: settings.max_text_chars]
    file_check = inspect_file(file.filename or "", data)
    return FileTextOut(filename=file.filename or "", text=text, chars=len(text), file_check=file_check)
