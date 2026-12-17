"""Measure the Claude scan against labelled cases. Calls the real API, so it costs money.

    .venv/bin/python -m evals.run_eval                # every case once
    .venv/bin/python -m evals.run_eval --repeat 3     # consistency: each case 3 times, no cache
    .venv/bin/python -m evals.run_eval --case hr-vs-clinical
    .venv/bin/python -m evals.run_eval --engine semantic   # the free local engine, no API
    .venv/bin/python -m evals.run_eval --engine hybrid     # the local engine, with Claude's second look

Writes a JSON report to evals/results/.
"""

import argparse
import json
import os
import sys
import tempfile
from datetime import UTC, datetime
from functools import partial
from pathlib import Path

from sqlalchemy.orm import sessionmaker

from app.ai.claude import AIUnavailable
from app.ai.scan import ai_scan
from app.ai.second_look import second_look
from app.config import settings
from app.db import Base, make_engine
from app.engine.assess import keyword_pattern
from app.engine.bridge import BRIDGE_SOURCES
from app.engine.semantic.engine import semantic_scan
from app.engine.semantic.parse import WORK_SECTIONS, parse_jd, resume_sections
from evals.all_cases import CASES
from evals.cases import Case

# List prices, USD per million tokens (Haiku 5.5: prompts up to 100K tokens).
PRICES_PER_MTOK = {
    "claude-opus-5-5": {"input": 4.0, "output": 20.0},
    "claude-sonnet-5-5": {"input": 2.0, "output": 10.0},
    "claude-haiku-5-5": {"input": 0.10, "output": 0.50},
}
PRICE_PER_MTOK = PRICES_PER_MTOK.get(settings.ai_model, PRICES_PER_MTOK["claude-opus-5-5"])
RESULTS_DIR = Path(__file__).parent / "results"


def fresh_session():
    """A throwaway database per run, so the result cache never hides model variance."""
    path = Path(tempfile.mkdtemp(prefix="techparity-eval-")) / "eval.db"
    engine = make_engine(f"sqlite:///{path}")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def find_requirement(metrics: dict, needle: str, jd: str = "") -> dict | None:
    """The requirement a check refers to: one whose name matches first, then one whose text does."""
    needle = needle.lower()
    bullets = metrics["bullets"]
    by_name = [b for b in bullets if any(needle in t["name"].lower() for t in b["terms"])]
    by_text = [b for b in bullets if needle in b["text"].lower()]
    if by_name or by_text:
        return (by_name or by_text)[0]
    # A term the job asks for on several lines is one requirement; the check may quote another of its lines.
    asked = {r.id: " | ".join(r.asked_in).lower() for r in parse_jd(jd).requirements}
    return next((b for b in bullets if needle in asked.get(b["id"], "")), None)


def false_flags(case: Case, metrics: dict) -> list[str]:
    """Terms flagged unsupported_claim although the resume shows them in a role: labelled in `case.backed`, or
    named on a line under an experience or projects heading (checked per line, independently of the engine's units).
    """
    lines = case.resume.splitlines()
    work = [line for line, section in zip(lines, resume_sections(lines), strict=True) if section in WORK_SECTIONS]
    backed = {term.lower() for term in case.backed}
    return [
        f["term"]
        for f in (metrics.get("credibility") or {"flags": []})["flags"]
        if f["kind"] == "unsupported_claim"
        and (f["term"].lower() in backed or any(keyword_pattern(f["term"]).search(line) for line in work))
    ]


def unbacked_bridges(metrics: dict) -> list[str]:
    """Parity Bridge invariant: every suggested rewording rests on a Tech KB parity link or a specific O*NET category.
    Returns the requirement ids of bridges that don't."""
    source = {b["id"]: b.get("equivalence_source") for b in metrics["bullets"]}
    return [
        b["requirement_id"]
        for b in metrics.get("bridges", [])
        if source.get(b["requirement_id"]) not in BRIDGE_SOURCES or b["source"] != source[b["requirement_id"]]
    ]


def run_case(case: Case, engine: str) -> dict:
    if engine == "semantic":
        metrics = semantic_scan(case.jd, case.resume)
    elif engine == "hybrid":
        metrics = semantic_scan(case.jd, case.resume, second_look=partial(second_look, None))
        if error := metrics["second_look"].get("error"):
            raise AIUnavailable(error)
    else:
        with fresh_session() as db:
            metrics = ai_scan(db, case.jd, case.resume)
    checks = []
    for check in case.checks:
        bullet = find_requirement(metrics, check.find, case.jd)
        got = bullet["ai_status"] if bullet else "not extracted"
        checks.append(
            {
                "find": check.find,
                "expected": list(check.ok),
                "got": got,
                "pass": got in check.ok,
                "requirement": bullet["text"] if bullet else None,
                "reason": bullet.get("reason") if bullet else None,
            }
        )
    claimed = sum(b["ai_status"] != "missing" for b in metrics["bullets"]) + metrics["evidence_rejected"]
    tokens = {
        "input": sum(u["input_tokens"] for u in metrics["usage"]),
        "output": sum(u["output_tokens"] for u in metrics["usage"]),
    }
    lo, hi = case.overall
    flags = (metrics.get("credibility") or {"flags": []})["flags"]
    return {
        "case": case.id,
        "overall": metrics["overall"],
        "overall_ok": lo <= metrics["overall"] <= hi,
        "domain_fit": metrics["domain"]["fit"],
        "domain_ok": metrics["domain"]["fit"] in case.domain_fit,
        "checks": checks,
        "flags": sorted({f["kind"] for f in flags}),
        "flags_ok": case.flags is None or {f["kind"] for f in flags} == set(case.flags),
        "flags_labelled": case.flags is not None,
        "unsupported_flags": sum(f["kind"] == "unsupported_claim" for f in flags),
        "false_flags": false_flags(case, metrics),
        "bridges": len(metrics.get("bridges", [])),
        "unbacked_bridges": unbacked_bridges(metrics),
        "requirements": len(metrics["bullets"]),
        "claimed": claimed,
        "evidence_rejected": metrics["evidence_rejected"],
        "tokens": tokens,
        "ms": metrics["duration_ms"],
        "cost_usd": (tokens["input"] * PRICE_PER_MTOK["input"] + tokens["output"] * PRICE_PER_MTOK["output"]) / 1e6,
    }


def pct(numerator: float, denominator: float) -> str:
    return f"{100 * numerator / denominator:.1f}%" if denominator else "n/a"


def summarize(runs: list[dict], repeat: int) -> dict:
    checks = [c for r in runs for c in r["checks"]]
    claimed = sum(r["claimed"] for r in runs)
    labelled = sum(r["flags_labelled"] for r in runs)
    summary = {
        "runs": len(runs),
        "requirement_check_accuracy": pct(sum(c["pass"] for c in checks), len(checks)),
        "domain_fit_accuracy": pct(sum(r["domain_ok"] for r in runs), len(runs)),
        "score_in_expected_range": pct(sum(r["overall_ok"] for r in runs), len(runs)),
        "evidence_validity": pct(claimed - sum(r["evidence_rejected"] for r in runs), claimed),
        # Truth Guard: unsupported_claim flags on skills the resume does show in a role, out of all raised.
        "false_flag_rate": pct(sum(len(r["false_flags"]) for r in runs), sum(r["unsupported_flags"] for r in runs)),
        "flags_as_expected": pct(sum(r["flags_ok"] for r in runs if r["flags_labelled"]), labelled),
        "bridges_offered": sum(r["bridges"] for r in runs),
        "bridges_without_kb_or_onet": sum(len(r["unbacked_bridges"]) for r in runs),
        "total_cost_usd": round(sum(r["cost_usd"] for r in runs), 4),
    }
    if repeat > 1:
        by_case: dict[str, list[dict]] = {}
        for r in runs:
            by_case.setdefault(r["case"], []).append(r)
        stable, total, spreads = 0, 0, []
        for case_runs in by_case.values():
            spreads.append(max(r["overall"] for r in case_runs) - min(r["overall"] for r in case_runs))
            for i in range(len(case_runs[0]["checks"])):
                total += 1
                stable += len({r["checks"][i]["got"] for r in case_runs}) == 1
        summary["check_consistency_across_runs"] = pct(stable, total)
        summary["max_score_spread_points"] = max(spreads)
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--case", action="append", help="run only these case ids")
    parser.add_argument("--engine", choices=["claude", "semantic", "hybrid"], default="claude")
    parser.add_argument("--split", choices=["dev", "holdout", "fresh", "blind2", "all"], default="all")
    args = parser.parse_args()

    if args.engine != "semantic" and not os.getenv("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY is not set (put it in backend/.env). The eval calls the real API.")
        return 2
    cases = [c for c in CASES if (not args.case or c.id in args.case) and args.split in ("all", c.split)]
    label = (
        "local semantic engine" if args.engine == "semantic" else f"{settings.ai_model}, effort {settings.ai_effort}"
    )
    print(f"{label}: {len(cases)} cases x {args.repeat}\n")

    runs = []
    for _ in range(args.repeat):
        for case in cases:
            try:
                result = run_case(case, args.engine)
            except AIUnavailable as exc:
                print(f"  {case.id:<18} ERROR {exc}")
                continue
            runs.append(result)
            failed = [
                f"{c['find']}: expected {'/'.join(c['expected'])}, got {c['got']}"
                for c in result["checks"]
                if not c["pass"]
            ]
            failed += [f"false flag: {term} is shown in a role" for term in result["false_flags"]]
            failed += [f"bridge for {rid} has no Tech KB or O*NET basis" for rid in result["unbacked_bridges"]]
            if not result["flags_ok"]:
                failed.append(f"flags: expected {'/'.join(case.flags or ()) or 'none'}, got {result['flags']}")
            flags = "" if result["overall_ok"] and result["domain_ok"] and not failed else "  <-- check"
            print(
                f"  {case.id:<18} overall {result['overall']:>3}  domain {result['domain_fit']:<9} "
                f"checks {sum(c['pass'] for c in result['checks'])}/{len(result['checks'])}{flags}"
            )
            for line in failed:
                print(f"      x {line}")

    summary = summarize(runs, args.repeat)
    print("\n" + "\n".join(f"{key:<32} {value}" for key, value in summary.items()))

    RESULTS_DIR.mkdir(exist_ok=True)
    out = RESULTS_DIR / f"{datetime.now(UTC):%Y%m%dT%H%M%SZ}.json"
    out.write_text(
        json.dumps(
            {"model": settings.ai_model, "effort": settings.ai_effort, "summary": summary, "runs": runs}, indent=2
        )
    )
    print(f"\nReport: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
