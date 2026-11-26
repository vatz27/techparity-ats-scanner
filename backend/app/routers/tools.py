"""Tech KB search (FR-KB-01) and file-to-text extraction (FR-INPUT-02)."""

from typing import Annotated

from fastapi import APIRouter, File, HTTPException, Query, UploadFile, status

from app.config import settings
from app.engine import techkb
from app.engine.health import inspect_file
from app.limits import UploadUser
from app.parsing import UnreadableFile, UnsupportedFile, extract_text
from app.schemas import FileTextOut, KbOut, TermOut
from app.security import CurrentUser

router = APIRouter(prefix="/api", tags=["tools"])


@router.get("/kb", response_model=KbOut)
def kb(
    _: CurrentUser,
    q: Annotated[str, Query(max_length=80)] = "",
    category: str | None = None,
) -> KbOut:
    terms = techkb.search(q, category)
    return KbOut(
        categories=techkb.CATEGORIES,
        total=len(techkb.TERMS),
        terms=[
            TermOut(
                id=t.id,
                name=t.name,
                category=t.category,
                aliases=list(t.aliases),
                parity=[techkb.TERMS_BY_ID[p].name for p in t.parity],
                modern=t.modern,
                description=t.description,
            )
            for t in terms
        ],
    )


@router.post("/files/text", response_model=FileTextOut)
def file_text(file: Annotated[UploadFile, File()], _: UploadUser) -> FileTextOut:
    # A plain def runs in the threadpool, so a slow PDF or DOCX parse can't block the event loop.
    data = file.file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        limit_mb = settings.max_upload_bytes // (1024 * 1024)
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, detail=f"File is larger than {limit_mb} MB")
    try:
        text = extract_text(file.filename or "", data)
    except UnsupportedFile as exc:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail=str(exc)) from exc
    except UnreadableFile as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    text = text[: settings.max_text_chars]
    file_check = inspect_file(file.filename or "", data)
    return FileTextOut(filename=file.filename or "", text=text, chars=len(text), file_check=file_check)
