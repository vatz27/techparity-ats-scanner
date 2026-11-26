"""Parity Bridge: reword a resume line so a keyword ATS finds the job's term, without claiming the tool.

A requirement met by an equivalent ("Managed OpenShift clusters" for Kubernetes) gets the line
"Managed OpenShift (comparable to Kubernetes) clusters". Only equivalences backed by a Tech KB parity link or a shared
specific O*NET category are bridged. Matches by meaning or by family are not: whether they relate is the candidate's
call. Nor is a tool that is an instance of the other term ("Jenkins" for CI/CD). Pure: no I/O.
"""

from app.engine.assess import keyword_pattern
from app.engine.edits import MAX_LINE_CHARS
from app.engine.techkb import UMBRELLAS

BRIDGE_SOURCES = {"parity", "onet_category"}


def _why(row: dict) -> str:
    if row["equivalence_source"] == "parity":
        # Name the spelling the bridge attaches to: "Active Directory (SSO) and OAuth 2.0 ...".
        spelling, name = row["equivalent_spelling"], row["resume_equivalent"]
        tool = spelling if spelling.lower() == name.lower() else f"{spelling} ({name})"
        return f"{tool} and {row['label']} do the same job (Tech KB)"
    return f"{row['resume_equivalent']} and {row['label']} are both in O*NET category {row['equivalence_category']}"


def _bridgeable(row: dict, resume_lines: list[str]) -> bool:
    line = row.get("evidence_line")
    return (
        row["status"] == "equivalent"
        and row.get("equivalence_source") in BRIDGE_SOURCES
        and not row["literal"]
        and line is not None
        and line < len(resume_lines)
        and not UMBRELLAS & set(row.get("parity_ids", ()))
        # The line already names the job's term: rewording adds nothing.
        and not any(keyword_pattern(k).search(resume_lines[line]) for k in row["keywords"])
    )


def bridges(rows: list[dict], resume_lines: list[str]) -> list[dict]:
    """One suggested replace_line edit per bridgeable requirement. A line can take several, each after a different
    tool ("OpenShift" and "ARM templates"); apply_edits combines them when they are accepted together."""
    found, used = [], set()
    for row in rows:
        if not _bridgeable(row, resume_lines):
            continue
        old = resume_lines[row["evidence_line"]]
        match = keyword_pattern(row["equivalent_spelling"]).search(old)
        new = f"{old[: match.end()]} (comparable to {row['label']}){old[match.end() :]}" if match else ""
        if not new or len(new) > MAX_LINE_CHARS or (row["evidence_line"], match.end()) in used:
            continue
        used.add((row["evidence_line"], match.end()))
        found.append(
            {
                "requirement_id": row["id"],
                "line": row["evidence_line"],
                "old": old,
                "new": new,
                "why": _why(row),
                "source": row["equivalence_source"],
            }
        )
    return found
