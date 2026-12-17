"""Live job search for job seekers (/api/jobs/search): free public job boards, scored against one of their resumes."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.db import DbSession
from app.models import Resume
from app.schemas import DbId
from app.security import SeekerUser
from app.studio import jobs

router = APIRouter(prefix="/api/jobs", tags=["jobs"])

Term = Annotated[str, Query(max_length=80)]


@router.get("/search")
def search(
    user: SeekerUser,
    db: DbSession,
    role: Term = "",
    country: Term = "",
    level: Term = "",
    tech: Term = "",
    include_remote: bool = True,
    resume_id: DbId | None = None,
) -> dict:
    """A plain def: the job boards are called in parallel threads with a short timeout each. Only the search terms
    are sent to them; the resume is used here, for the fit scores."""
    data = None
    if resume_id is not None:
        resume = db.get(Resume, resume_id)
        if resume is None or (resume.owner_id != user.id and not user.is_admin):
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Resume not found")
        data = resume.data
    try:
        return jobs.search(role, country, level, tech, include_remote, profile=data)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
