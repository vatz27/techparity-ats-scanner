"""Truth Guard credibility flags, with the real embedding model (downloaded once, then cached)."""

import time

from app.engine import truth
from app.engine.assess import score_rows
from app.engine.merge import auto_merge
from app.engine.semantic.embedder import embed
from app.engine.semantic.engine import semantic_scan
from app.engine.semantic.glossary import expand
from app.engine.semantic.parse import parse_resume
from evals.cases import CASES, HR_JD, HR_RESUME, LINE_COOK_DUMP, LINE_COOK_JD

K8S_JD = """Platform Engineer
Requirements
- Run production workloads on Kubernetes
Nice to have
- Terraform"""

COPY_JD = """Operations Coordinator
Requirements
- Coordinate daily schedules between drivers, warehouse staff and customers
- Prepare weekly reports on delivery performance for the management team
- Resolve customer complaints about late or damaged shipments quickly
- Maintain accurate records of inventory movements in the warehouse"""


def kinds(metrics: dict) -> list[str]:
    return [f["kind"] for f in metrics["credibility"]["flags"]]


def role_resume(bullets: str, skills: str = "Kubernetes, Docker") -> str:
    return f"Asha R\nEXPERIENCE\nPlatform Engineer, Acme (Jan 2021 - Present)\n{bullets}\nSKILLS\n{skills}"


class TestUnsupportedClaim:
    def test_skill_only_in_the_skills_block_is_flagged(self):
        metrics = semantic_scan(K8S_JD, role_resume("- Built Docker images for 12 services"))
        (flag,) = metrics["credibility"]["flags"]
        assert flag["kind"] == "unsupported_claim"
        assert flag["term"] == "Kubernetes"
        assert flag["requirement_id"] == next(b["id"] for b in metrics["bullets"] if b["literal"] == "Kubernetes")
        assert flag["line"] == 5  # the skills line
        assert metrics["credibility"]["unsupported_count"] == 1

    def test_skill_also_in_a_role_bullet_is_not_flagged(self):
        metrics = semantic_scan(K8S_JD, role_resume("- Ran 40 services on Kubernetes"))
        assert metrics["credibility"] == {"flags": [], "unsupported_count": 0}

    def test_bullets_that_read_like_headings_do_not_end_the_role(self):
        bullets = "- Coached interview skills\n- Ran 40 services on Kubernetes\n- Built Terraform modules for 12 teams"
        metrics = semantic_scan(K8S_JD, role_resume(bullets, skills="Kubernetes, Terraform"))
        assert metrics["credibility"]["flags"] == []
        assert metrics["resume_map"]["roles"][0]["end_line"] == 5

    def test_must_haves_are_listed_first(self):
        metrics = semantic_scan(K8S_JD, role_resume("- Wrote runbooks", skills="Terraform, Kubernetes"))
        assert [f["term"] for f in metrics["credibility"]["flags"]] == ["Kubernetes", "Terraform"]

    def test_acronym_backed_by_its_meaning_in_a_role(self):
        jd = "Marketing Analyst\nRequirements\n- Marketing analytics with GA4"
        resume = role_resume("- Built weekly dashboards in Google Analytics 4", skills="GA4")
        assert "unsupported_claim" not in kinds(semantic_scan(jd, resume))


class TestRepetition:
    def test_term_repeated_seven_times_is_flagged(self):
        bullets = "\n".join(f"- Kubernetes cluster {n}" for n in range(6))
        flags = semantic_scan(K8S_JD, role_resume(bullets))["credibility"]["flags"]
        (flag,) = [f for f in flags if f["kind"] == "repetition"]
        assert flag["term"] == "Kubernetes"
        assert "7 times" in flag["message"]

    def test_term_repeated_four_times_is_not_flagged(self):
        bullets = "\n".join(f"- Kubernetes cluster {n}" for n in range(3))
        assert "repetition" not in kinds(semantic_scan(K8S_JD, role_resume(bullets)))


class TestJdCopy:
    def test_three_lines_pasted_from_the_jd_are_flagged(self):
        pasted = COPY_JD.splitlines()[2:5]
        resume = "Ravi K\nEXPERIENCE\nCoordinator, FastShip (2021 - 2024)\n" + "\n".join(pasted)
        flags = [f for f in semantic_scan(COPY_JD, resume)["credibility"]["flags"] if f["kind"] == "jd_copy"]
        assert [f["line"] for f in flags] == [3, 4, 5]
        assert all(f["requirement_id"] for f in flags)

    def test_two_pasted_lines_are_not_enough(self):
        resume = "Ravi K\nEXPERIENCE\nCoordinator, FastShip (2021 - 2024)\n" + "\n".join(COPY_JD.splitlines()[2:4])
        assert "jd_copy" not in kinds(semantic_scan(COPY_JD, resume))

    def test_tailored_resume_is_not_flagged(self):
        assert "jd_copy" not in kinds(semantic_scan(HR_JD, HR_RESUME))


class TestNoRoleEvidence:
    def test_keyword_dump_is_capped_at_50(self):
        metrics = semantic_scan(LINE_COOK_JD, LINE_COOK_DUMP)
        assert metrics["overall"] <= truth.EVIDENCE_CAP
        assert metrics["views"]["recruiter"] <= truth.EVIDENCE_CAP
        assert metrics["evidence_cap"] == truth.EVIDENCE_CAP
        assert kinds(metrics) == ["no_role_evidence"]
        assert "capped at 50" in metrics["credibility"]["flags"][0]["message"]

    def test_a_phrase_that_reads_like_a_heading_is_not_a_role(self):
        dump = "Line Cook\nSKILLS\nKubernetes, Terraform\nCustomer experience\nKubernetes Terraform"
        metrics = semantic_scan(K8S_JD, dump)
        assert metrics["evidence_cap"] == truth.EVIDENCE_CAP
        assert metrics["overall"] <= truth.EVIDENCE_CAP

    def test_an_empty_experience_heading_is_not_enough(self):
        metrics = semantic_scan(K8S_JD, "Asha R\nKubernetes\nEXPERIENCE\nSKILLS\nKubernetes")
        assert "no_role_evidence" in kinds(metrics)

    def test_undated_experience_section_is_enough(self):
        metrics = semantic_scan(K8S_JD, "Asha R\nEXPERIENCE\n- Ran 40 services on Kubernetes")
        assert "no_role_evidence" not in kinds(metrics)
        assert metrics["evidence_cap"] is None

    def test_cap_only_lowers_the_score(self):
        rows = [{"importance": "must", "status": "met", "keywords": ["X"], "literal": "X", "kind": "tool"}]
        assert score_rows(rows, "same")["overall"] == 100
        assert score_rows(rows, "same", evidence_cap=50)["overall"] == 50
        assert score_rows(rows, "different", evidence_cap=50)["overall"] == 35


class TestLegacyBlock:
    def test_auto_merge_block_is_flagged(self):
        merged, _ = auto_merge(
            role_resume("- Ran 40 services on Kubernetes"), [{"name": "Terraform", "category": "IaC"}]
        )
        metrics = semantic_scan(K8S_JD, merged)
        (flag,) = [f for f in metrics["credibility"]["flags"] if f["kind"] == "legacy_block"]
        assert merged.splitlines()[flag["line"]] == "ATS-ALIGNED SKILLS"
        # The merged keyword is a skills-list claim like any other.
        assert any(
            f["kind"] == "unsupported_claim" and f["term"] == "Terraform" for f in metrics["credibility"]["flags"]
        )

    def test_resume_without_the_block_is_not_flagged(self):
        assert "legacy_block" not in kinds(semantic_scan(K8S_JD, role_resume("- Ran 40 services on Kubernetes")))


def test_every_flag_links_to_a_line_or_requirement():
    for case in CASES:
        metrics = semantic_scan(case.jd, case.resume)
        ids = {b["id"] for b in metrics["bullets"]}
        lines = case.resume.splitlines()
        for flag in metrics["credibility"]["flags"]:
            assert flag["line"] is not None or flag["requirement_id"] is not None, (case.id, flag)
            assert flag["line"] is None or 0 <= flag["line"] < len(lines), (case.id, flag)
            assert flag["requirement_id"] is None or flag["requirement_id"] in ids, (case.id, flag)


def test_resume_map_is_in_the_metrics():
    metrics = semantic_scan(HR_JD, HR_RESUME)
    lines = HR_RESUME.splitlines()
    (role,) = metrics["resume_map"]["roles"]
    assert role["title"] == "HR Generalist, Brightwave Logistics"
    assert lines[role["end_line"]].startswith("- Coordinated semi-annual")
    assert [lines[i] for i in metrics["resume_map"]["skills_lines"]] == [lines[16]]


def test_truth_guard_is_fast():
    """It adds dot products and regex counts on vectors the scan already embedded and cached."""
    case = next(c for c in CASES if c.id == "sde-vs-sde")
    rows = semantic_scan(case.jd, case.resume)["bullets"]  # warms the model and the vector cache
    cv = parse_resume(case.resume)
    unit_vectors = embed([expand(u) for u in cv.units])
    jd_vectors = dict(zip([r["id"] for r in rows], embed([expand(r["text"]) for r in rows]), strict=True))
    started = time.perf_counter()
    truth.credibility(rows, cv, unit_vectors, jd_vectors)
    assert time.perf_counter() - started < 0.030
