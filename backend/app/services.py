import copy
import hashlib
import re

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.engine import ats
from app.engine.assess import keyword_pattern, rows_from_bullets
from app.engine.cover_letter import cover_letter
from app.engine.edits import StaleEdit, apply_edits
from app.engine.gain import gains
from app.engine.health import resume_health
from app.engine.lift import lift_plan
from app.engine.merge import auto_merge, merged_lines, split_merged
from app.engine.skills_line import answered_terms, appends_terms
from app.models import Audit, AuditVersion, Resume, SkillAnswer, User, utcnow
from app.scanner import effective_engine, run_scan
from app.schemas import AnswerOut, AuditOut, AuditSummary, VersionOut, VersionSummary
from app.studio.catalog import completeness
from app.studio.readiness import ats as readiness
from app.studio.rules import parse_resume_text
from app.studio.text import apply_line_edits, plain_data, render_text


def version_summary(version: AuditVersion) -> VersionSummary:
    m = version.metrics
    # Versions scanned before the two views existed: the same numbers, read from the older keys.
    views = m.get("views") or {
        "ats": m["keyword_exactness"],
        "recruiter": min(m.get("domain", {}).get("cap", 100), m["stack_parity"]),
    }
    return VersionSummary(
        label=version.label,
        overall=m["overall"],
        stack_parity=m["stack_parity"],
        keyword_exactness=m["keyword_exactness"],
        seniority=m["seniority"],
        ats_view=views["ats"],
        recruiter_view=views["recruiter"],
        missing_count=len(m["missing"]),
        created_at=version.created_at,
    )


def audit_summary(audit: Audit) -> AuditSummary:
    return AuditSummary(
        id=audit.id,
        title=audit.title,
        owner_id=audit.owner_id,
        owner_name=audit.owner.name,
        created_at=audit.created_at,
        updated_at=audit.updated_at,
        version_count=len(audit.versions),
        first=version_summary(audit.versions[0]),
        latest=version_summary(audit.latest),
        resume_id=audit.resume_id,
    )


def audit_out(audit: Audit, resume_updated: bool | None = None, notice: str | None = None) -> AuditOut:
    return AuditOut(
        id=audit.id,
        title=audit.title,
        owner_id=audit.owner_id,
        owner_name=audit.owner.name,
        created_at=audit.created_at,
        updated_at=audit.updated_at,
        versions=[
            VersionOut(
                id=v.id,
                label=v.label,
                note=v.note,
                jd_text=v.jd_text,
                resume_text=v.resume_text,
                metrics=v.metrics,
                changes=v.changes,
                created_at=v.created_at,
            )
            for v in audit.versions
        ],
        answers=[AnswerOut.model_validate(answer) for answer in audit.answers],
        resume_id=audit.resume_id,
        resume_updated=resume_updated,
        notice=notice,
    )


def _with_health(metrics: dict, audit: Audit, jd_text: str, resume_text: str, file_check: dict | None) -> dict:
    """Resume health next to the scores. For requirement-based engines its job-title and readable-format checks
    are part of the ATS view, so the overall, the Check-in gain estimates and Path to 85% are re-scored with it.
    Later versions keep the uploaded file's layout checks, since the file is still the one the user sends."""
    if file_check is None and audit.versions:
        file_check = audit.versions[-1].metrics.get("file_check")
    health = resume_health(resume_text, jd_text, audit.title, file_check)
    metrics = {**metrics, "health": health, **({"file_check": file_check} if file_check else {})}
    if "ats" in metrics:  # requirement-based engines: the ATS view also weighs job title and readable format
        full = ats.breakdown(metrics["bullets"], health)
        shown_cap = min(metrics.get("evidence_cap") or 100, metrics.get("years_cap") or 100)
        overall = ats.overall(metrics["stack_parity"], full["score"], metrics["domain"]["cap"], shown_cap)
        metrics = {**metrics, "ats": full, "overall": overall, "views": {**metrics["views"], "ats": full["score"]}}
        rows, fit, cap = rows_from_bullets(metrics["bullets"]), metrics["domain"]["fit"], metrics.get("evidence_cap")
        if "gaps" in metrics:
            metrics["gaps"] = gains(rows, fit, cap, health)
        if "lift" in metrics:
            metrics["lift"] = lift_plan(rows, metrics["domain"], resume_text, cap, health)
    return metrics


def _append_version(
    db: Session,
    audit: Audit,
    jd_text: str,
    resume_text: str,
    note: str,
    engine: str | None = None,
    file_check: dict | None = None,
) -> AuditVersion:
    version = AuditVersion(
        index=len(audit.versions),
        note=note,
        jd_text=jd_text,
        resume_text=resume_text,
        metrics=_with_health(
            run_scan(db, jd_text, resume_text, engine, title=audit.title), audit, jd_text, resume_text, file_check
        ),
    )
    audit.versions.append(version)
    audit.updated_at = utcnow()
    return version


def _commit_version(db: Session) -> None:
    """Two changes to one audit at the same moment both want the next version number; the later one is told to retry."""
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Another change to this audit was just saved. Reload the page and try again",
        ) from None


def create_audit(
    db: Session,
    owner: User,
    title: str,
    jd_text: str,
    resume_text: str,
    engine: str | None = None,
    file_check: dict | None = None,
    resume_id: int | None = None,
) -> Audit:
    audit = Audit(owner=owner, title=title, resume_id=resume_id)
    db.add(audit)
    _append_version(db, audit, jd_text, resume_text, "Initial scan", engine, file_check)
    db.commit()
    return audit


def add_resume_version(
    db: Session, audit: Audit, resume_text: str, note: str, engine: str | None = None, changes: list[dict] | None = None
) -> AuditVersion:
    if len(audit.versions) >= settings.max_versions_per_audit:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail=f"This audit has reached its limit of {settings.max_versions_per_audit} versions. Start a new audit",
        )
    version = _append_version(db, audit, audit.latest.jd_text, resume_text, note, engine)
    version.changes = changes
    _commit_version(db)
    return version


def add_scan_version(db: Session, audit: Audit, jd_text: str, resume_text: str, note: str) -> AuditVersion:
    """A new version of an audit with its own job description (a Resume builder rescan may target another job)."""
    if len(audit.versions) >= settings.max_versions_per_audit:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail=f"This audit has reached its limit of {settings.max_versions_per_audit} versions. Start a new audit",
        )
    version = _append_version(db, audit, jd_text, resume_text, note)
    _commit_version(db)
    return version


def merge_missing(db: Session, audit: Audit) -> list[str]:
    """Saves the merged text as the next version and returns the added names. The linked saved resume is left as it is:
    these are the job's words, not yet the user's claims, and that resume is what employers receive."""
    latest = audit.latest
    declined = frozenset(a.requirement_id for a in audit.answers if a.answer == "no")
    resume_text, added = auto_merge(latest.resume_text, latest.metrics["missing"], declined)
    add_resume_version(db, audit, resume_text, f"Auto-Merge: added {_plural(len(added), 'keyword')}")
    return added


def _plural(count: int, word: str) -> str:
    return f"{count} {word}{'s' if count != 1 else ''}"


def _check_answered(audit: Audit, edits: list[dict]) -> None:
    """A Check-in bullet is added only for a requirement the user answered Yes or Some to."""
    answered = {a.requirement_id for a in audit.answers if a.answer in ("yes", "some")}
    if any(edit.get("requirement_id") not in answered for edit in edits):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Every Check-in bullet needs a Yes or Some answer saved for its requirement first",
        )
    # A Check-in changes an existing line only to add answered terms to one of the resume's skills lines.
    metrics = audit.latest.metrics
    terms = answered_terms(metrics.get("bullets", []), answered)
    skills_lines = set((metrics.get("resume_map") or {}).get("skills_lines", []))
    if any(
        e["type"] == "replace_line" and (e["line"] not in skills_lines or not appends_terms(e["old"], e["text"], terms))
        for e in edits
    ):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="A Check-in can only add the job's term for a Yes or Some answer to the skills line",
        )


def _check_bridges(audit: Audit, edits: list[dict]) -> None:
    """A Parity Bridge edit is only ever one of the rewordings the latest scan suggested, exactly as suggested."""
    bridges = audit.latest.metrics.get("bridges", [])
    for edit in edits:
        if edit["type"] != "replace_line" or not any(
            (b["line"], b["new"]) == (edit["line"], edit["text"])
            and edit.get("requirement_id") in (None, b["requirement_id"])
            for b in bridges
        ):
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="A Parity Bridge edit must be one of the rewordings this report suggests",
            )


# What is left of a line once a skill is cut must be the same words in the same order; only separators may change.
_SEPARATORS = re.compile(r"[\s,;|/•·()\[\]]+")


def _words(text: str) -> list[str]:
    return [word for word in _SEPARATORS.split(text) if word]


def _removes_flagged_skill(edit: dict, flags: list[dict]) -> bool:
    for flag in flags:
        if flag["kind"] != "unsupported_claim" or not flag["term"] or flag["line"] != edit["line"]:
            continue
        if edit.get("requirement_id") not in (None, flag["requirement_id"]):
            continue
        pattern = keyword_pattern(flag["term"])
        if not pattern.search(edit["old"]):
            continue
        rest = pattern.sub(" ", edit["old"])
        # A line that held only the skill (and a bullet or separators) is deleted, which the empty text asks for.
        if not re.search(r"\w", rest):
            return edit["text"] == ""
        if edit["text"] and _words(edit["text"]) == _words(rest):
            return True
    return False


def _check_truth_guard(audit: Audit, edits: list[dict]) -> None:
    """Truth Guard's "Remove line": cut a listed-but-not-shown skill from the line the latest scan flagged."""
    flags = (audit.latest.metrics.get("credibility") or {}).get("flags", [])
    if any(edit["type"] != "replace_line" or not _removes_flagged_skill(edit, flags) for edit in edits):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="A Truth Guard edit can only remove a flagged skill from its line",
        )


def _drop_emptied_lines(resume_text: str, edits: list[dict]) -> str:
    """Delete the lines a Truth Guard edit emptied. Replacing lines doesn't renumber them, so the indexes still hold."""
    emptied = {edit["line"] for edit in edits if not edit["text"]}
    return "".join(line for index, line in enumerate(resume_text.splitlines(keepends=True)) if index not in emptied)


_NOTES = {
    "checkin": lambda n: f"Skill Check-in: added {_plural(n, 'bullet')}",
    "bridge": lambda n: f"Parity Bridge: reworded {_plural(n, 'line')}",
    "truthguard": lambda n: f"Truth Guard: removed {_plural(n, 'unsupported skill')}",
}


def apply_resume_edits(db: Session, audit: Audit, edits: list[dict], source: str) -> tuple[AuditVersion, bool | None]:
    """Apply line edits to the latest resume text, then rescan it as the next version. Also returns whether the edits
    reached the linked saved resume (None: no linked resume)."""
    if source == "checkin":
        _check_answered(audit, edits)
    elif source == "bridge":
        _check_bridges(audit, edits)
    else:
        _check_truth_guard(audit, edits)
    try:
        resume_text = apply_edits(audit.latest.resume_text, edits)
    except StaleEdit as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    if source == "truthguard":
        resume_text = _drop_emptied_lines(resume_text, edits)
    if len(resume_text) > settings.max_text_chars:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"The edited resume would be over {settings.max_text_chars:,} characters",
        )
    # A Check-in's skills-line edits belong to its bullets, so the note counts one per requirement.
    note = _NOTES[source](len({e["requirement_id"] for e in edits}) if source == "checkin" else len(edits))
    changes = [{**edit, "source": source} for edit in edits]
    # Auto-Merge's keyword block was never in the saved resume, so an edit inside it has nothing to change there.
    block = merged_lines(audit.latest.resume_text.splitlines())
    own = [edit for edit in edits if edit["line"] not in block]
    version = add_resume_version(db, audit, resume_text, note, changes=changes)
    if not own:
        return version, None
    return version, _sync_resume(db, audit, lambda data: apply_line_edits(data, *_line_changes(own)))


def _line_changes(edits: list[dict]) -> tuple[list[tuple[str, str]], list[tuple[str, list[str]]]]:
    """Each replaced line's old and final text (several Parity Bridges on one line combine), and the bullets inserted
    after each line, in order."""
    replaced: dict[int, list[dict]] = {}
    inserted: dict[int, list[dict]] = {}
    for edit in edits:
        (inserted if edit["type"] == "insert_after_line" else replaced).setdefault(edit["line"], []).append(edit)
    lines = [
        (group[0]["old"], apply_edits(group[0]["old"], [{**e, "line": 0} for e in group]))
        for group in replaced.values()
    ]
    return lines, [(group[0]["old"], [e["text"] for e in group]) for group in inserted.values()]


def _sync_resume(db: Session, audit: Audit, change) -> bool | None:
    """Applies an accepted report change to the audit's linked saved resume, so its next scan keeps it. `change` edits
    the resume data in place and returns what it couldn't place. True: all of it reached the resume; False: some of it
    didn't (the audit keeps it anyway); None: no linked resume."""
    resume = db.get(Resume, audit.resume_id) if audit.resume_id else None
    if resume is None or resume.owner_id != audit.owner_id:
        return None
    data = copy.deepcopy(resume.data)
    missed = change(data)
    if data != resume.data:
        resume.data = data
        score_resume(resume)
        resume.updated_at = utcnow()
        db.commit()
    return not missed


def score_resume(resume: Resume) -> None:
    resume.ats_score = readiness(resume.data)["score"]
    resume.completeness = completeness(resume.data)


def _same_text(a: str, b: str) -> bool:
    return re.sub(r"\s+", " ", a).strip() == re.sub(r"\s+", " ", b).strip()


def unchanged_version(audit: Audit, jd_text: str, resume_text: str, engine: str | None = None) -> AuditVersion | None:
    """The latest version when scanning again would repeat it: same resume text, job description and engine (a scan
    that fell back from Claude may be retried)."""
    latest = audit.latest if audit.versions else None
    if (
        latest is None
        or latest.metrics.get("ai_error")
        or latest.metrics.get("engine") != (engine or effective_engine())
    ):
        return None
    return latest if _same_text(latest.resume_text, resume_text) and _same_text(latest.jd_text, jd_text) else None


def unchanged_notice(version: AuditVersion) -> str:
    return f"Nothing changed since {version.label}: same resume, job description and engine, so no new scan was run"


def _text_hash(text: str) -> str:
    return hashlib.sha256(re.sub(r"\s+", " ", text).strip().casefold().encode()).hexdigest()


def _resume_with_text(db: Session, owner: User, resume_text: str) -> Resume | None:
    """The owner's saved resume this text already is: its rendering, or a text one of its audits scanned."""
    wanted = _text_hash(resume_text)
    for resume in db.scalars(select(Resume).where(Resume.owner_id == owner.id).order_by(Resume.id)):
        if _text_hash(render_text(plain_data(resume.data))) == wanted:
            return resume
    scanned = select(Audit.resume_id, AuditVersion.resume_text).join(AuditVersion.audit)
    for resume_id, text in db.execute(scanned.where(Audit.owner_id == owner.id, Audit.resume_id.is_not(None))):
        if _text_hash(text) == wanted:
            return db.get(Resume, resume_id)
    return None


def adopt_resume(db: Session, owner: User, resume_text: str, source: str) -> Resume:
    """The saved resume for a pasted or uploaded text: an existing one with the same text, else a new one named after
    the candidate, so the scan appears in the Application Hub."""
    found = _resume_with_text(db, owner, resume_text)
    if found is not None:
        return found
    data = parse_resume_text(split_merged(resume_text)[0])  # Auto-Merge's keywords are not the user's own skills
    personal = data["personal"]
    title = " - ".join(x for x in (personal["name"], personal["headline"]) if x)
    now = utcnow()
    resume = Resume(
        owner_id=owner.id,
        title=(title or ("Uploaded resume" if source == "upload" else "Pasted resume"))[:200],
        source=source,
        data=data,
        open_to_employers=False,
        created_at=now,
        updated_at=now,
    )
    score_resume(resume)
    db.add(resume)
    db.flush()
    return resume


def version_cover_letter(audit: Audit, version: AuditVersion) -> dict:
    """The evidence-based cover letter for one saved version (both cover letter routes use this)."""
    return cover_letter(
        resume_text=version.resume_text,
        jd_text=version.jd_text,
        metrics=version.metrics,
        title=audit.title,
        answers=[{"requirement_id": a.requirement_id, "label": a.label, "answer": a.answer} for a in audit.answers],
        name=audit.owner.name,
    )


def save_answers(db: Session, audit: Audit, answers: list[dict]) -> None:
    """Save Check-in answers, one per requirement: answering again replaces the earlier answer."""
    ids = {bullet.get("id") for bullet in audit.latest.metrics["bullets"]}
    unknown = sorted({a["requirement_id"] for a in answers} - ids)
    if unknown:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, detail=f"No requirement {', '.join(unknown)} in this audit"
        )
    saved = {a.requirement_id: a for a in audit.answers}
    for answer in answers:
        row = saved.get(answer["requirement_id"])
        if row is None:
            row = saved[answer["requirement_id"]] = SkillAnswer(requirement_id=answer["requirement_id"])
            audit.answers.append(row)
        row.label, row.answer = answer["label"], answer["answer"]
    db.commit()


def rescan(db: Session, audit: Audit) -> AuditVersion:
    """Scan the latest text again with the current engine, e.g. after a Claude API key is added."""
    return add_resume_version(db, audit, audit.latest.resume_text, "Re-scan")


def get_visible_audit(db: Session, user: User, audit_id: int) -> Audit:
    audit = db.get(Audit, audit_id)
    # The owner, or any admin (admins have full access to every user's audits, by the owner's decision).
    # 404 rather than 403 for everyone else, so ids can't be probed.
    if audit is None or (audit.owner_id != user.id and not user.is_admin):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Audit not found")
    return audit
