"""Rules the local semantic scan must hold on every input (app/engine/semantic, experience.py, techkb.py, assess.py)."""

from datetime import date

import pytest

from app.engine.experience import experience_match, verdict_for
from app.engine.semantic.engine import semantic_scan
from app.engine.semantic.parse import parse_jd, parse_resume

TODAY = date(2026, 11, 28)
STATUSES = {"met", "equivalent", "partial", "missing"}


def scan(jd: str, resume: str) -> dict:
    return semantic_scan(jd, resume, today=TODAY)


def status(jd: str, resume: str, label: str) -> str:
    return next(b["ai_status"] for b in scan(jd, resume)["bullets"] if b["terms"][0]["name"] == label)


def one_requirement(label: str, line: str, section: str = "EXPERIENCE") -> str:
    """The status of a JD asking only for `label` against a resume naming `line` in one dated role or project. The
    row may carry the Tech KB name ("Google Cloud" is the row GCP)."""
    resume = f"Jane Roe\n{section}\nEngineer, Acme (Jan 2020 - Present)\n- {line}\n"
    (row,) = scan(f"Backend Engineer\nRequirements\n- {label}\n", resume)["bullets"]
    return row["ai_status"]


def signature(metrics: dict) -> tuple:
    return metrics["overall"], tuple((b["id"], b["ai_status"]) for b in metrics["bullets"])


# Rule 1: a skill the resume names in a role or project is never missing.
@pytest.mark.parametrize(
    ("label", "written"),
    [
        ("Python", "python"),
        ("Python", "PYTHON"),
        ("Node.js", "Node.js"),
        ("Node.js", "NodeJS"),
        ("Node.js", "nodejs"),
        ("Node.js", "node js"),
        ("C#", "C#"),
        ("C#", "c#"),
        ("C++", "C++"),
        ("C++", "c++"),
        (".NET", ".NET"),
        (".NET", ".net"),
        (".NET", "ASP.NET Core"),
        ("CI/CD", "CI/CD"),
        ("CI/CD", "ci/cd"),
        ("CI/CD", "CI / CD"),
        ("CI/CD", "CI-CD"),
        ("JavaScript", "javascript"),
        ("JavaScript", "JS"),
        ("TypeScript", "TS"),
        ("Kubernetes", "K8s"),
        ("Kubernetes", "k8s"),
        ("PostgreSQL", "Postgres"),
        ("PostgreSQL", "postgres"),
        ("GCP", "Google Cloud"),
        ("Google Cloud", "GCP"),
        ("Amazon Web Services", "AWS"),
        ("Go", "Golang"),
        ("React", "ReactJS"),
        ("GitHub Actions", "Github Actions"),
        ("Machine learning", "ML"),
        ("C", "C"),
        ("R", "R"),
        ("Scala", "Scala"),
    ],
)
def test_a_named_skill_is_never_missing(label, written):
    assert one_requirement(label, f"Built payment services with {written} in production") == "met"


@pytest.mark.parametrize(("label", "written"), [("Node.js", "node js"), ("C#", "c#"), ("Kubernetes", "k8s")])
def test_a_named_skill_under_projects_is_never_missing(label, written):
    assert one_requirement(label, f"Shipped a ledger with {written}", section="PROJECTS") == "met"


def test_one_negated_line_does_not_hide_another_that_names_the_skill():
    line = "Migrated VMs without Kubernetes at first\n- Ran Kubernetes clusters for 40 services"
    assert one_requirement("Kubernetes", line) == "met"


# Rule 2: a look-alike word is not the skill.
@pytest.mark.parametrize(
    ("label", "line"),
    [
        ("JavaScript", "Built services in Java and Spring"),
        ("Java", "Built UIs in JavaScript and React"),
        ("C", "Wrote C# and C++ services"),
        ("C", "Presented the roadmap to the C-suite"),
        ("R", "Ran a Research team and Reported results"),
        ("R", "R&D lead for robotics"),
        ("Go", "Owned the go-to market plan"),
        ("Go", "Go-to-market plan for 3 products"),
        ("Go", "Go-live in six weeks"),
        ("Excel", "Excellent communication and an excellent team player"),
        ("SQL", "Designed NoSQL data stores with MongoDB"),
        ("Scala", "Designed scalable systems for scale"),
    ],
)
def test_a_look_alike_is_not_a_match(label, line):
    assert one_requirement(label, line) == "missing"


def test_a_look_alike_in_the_jd_is_not_a_requirement():
    labels = {r.label for r in parse_jd("PM\nRequirements\n- Go-to-market strategy\n- R&D budgets\n").requirements}
    assert not labels & {"Go", "R", "C"}


# Rule 3: saying you lack, are learning or only studied a must-have is not having it.
@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("No experience with Kubernetes", "missing"),
        ("Not Kubernetes", "missing"),
        ("Learning Kubernetes", "missing"),
        ("Currently learning Kubernetes", "missing"),
        ("Planning to learn Kubernetes", "missing"),
        ("Want to learn Kubernetes next year", "missing"),
        ("Kubernetes (basic, coursework)", "partial"),
        ("Kubernetes basics through coursework", "partial"),
        # Not negation: the skill was used.
        ("Machine learning workloads with Kubernetes", "met"),
        ("Zero downtime on Kubernetes upgrades", "met"),
    ],
)
def test_negated_or_aspirational_mentions_are_not_met(line, expected):
    resume = f"Ravi K\nEXPERIENCE\nDevOps Engineer, Acme (Jan 2020 - Present)\n- Terraform for AWS\n- {line}\n"
    assert status("DevOps Engineer\nRequirements\n- Kubernetes\n- Terraform\n", resume, "Kubernetes") == expected


def test_learning_a_skill_earns_no_skill_years():
    jd = "Java Developer\nRequirements\n- 3+ years of Java\n"
    block = experience_match(
        parse_jd(jd), parse_resume("EXPERIENCE\nDev, Acme (Jan 2020 - Present)\n- Learning Java", TODAY), TODAY
    )
    assert block["lines"][0]["have"] == 0


# Rule 4: the same inputs give the same result, whatever the section order or whitespace.
JD = """Senior Backend Engineer
Requirements
- 5+ years of backend development experience
- Python and Django
- PostgreSQL and Redis
- Kubernetes and Docker in production
- CI/CD with GitHub Actions
Nice to have
- Kafka
- Terraform
"""
SECTIONS = {
    "head": "Asha Rao\nBackend Engineer",
    "experience": "EXPERIENCE\nSenior Engineer, PayCo (Jan 2019 - Present)\n- Built Django services on PostgreSQL and "
    "Redis\n- Ran Kubernetes and Docker in production\n- CI/CD with GitHub Actions for 30 repos\nEngineer, ShopX "
    "(Jun 2016 - Dec 2018)\n- Python APIs serving 2M users",
    "projects": "PROJECTS\nLedger (2021 - 2022)\n- Kafka event pipeline",
    "skills": "SKILLS\nPython, Django, PostgreSQL, Redis, Kafka",
    "education": "EDUCATION\nBSc Computer Science (2012 - 2016)",
}
RESUME = "\n".join(SECTIONS.values())


def test_five_runs_give_the_same_result():
    first = signature(scan(JD, RESUME))
    assert all(signature(scan(JD, RESUME)) == first for _ in range(4))


@pytest.mark.parametrize(
    ("jd", "resume"),
    [
        (JD, "\n".join(SECTIONS[k] for k in ["head", "skills", "education", "projects", "experience"])),
        (JD, "\n\n\n".join(f"  {line.replace(' ', '   ')}\t " for line in RESUME.splitlines()) + "\n\n"),
        (JD, RESUME.replace("\n", "\r\n")),
        ("\n\n".join(f" {line}  " for line in JD.splitlines()), RESUME),
    ],
    ids=["section-order", "blank-lines-and-spaces", "crlf", "jd-whitespace"],
)
def test_section_order_and_whitespace_do_not_change_the_result(jd, resume):
    assert signature(scan(jd, resume)) == signature(scan(JD, RESUME))


# Rule 5: years math.
def years_block(resume: str, jd: str = "Java Developer\nRequirements\n- 5+ years of experience\n") -> dict:
    return experience_match(parse_jd(jd), parse_resume(resume, TODAY), TODAY)


@pytest.mark.parametrize(
    ("dates", "start", "end"),
    [
        ("Jan 2020 - Dec 2021", "2020-01", "2021-12"),
        ("01/2020 - 12/2021", "2020-01", "2021-12"),
        ("2020–2022", "2020-01", "2022-12"),
        ("2019 - Present", "2019-01", "present"),
        ("Jan 2020 - Current", "2020-01", "present"),
        ("Jan 2020 - till date", "2020-01", "present"),
        ("Mar'21 - Present", "2021-03", "present"),
        ("Mar '21 - Jun '23", "2021-03", "2023-06"),
        ("Jan 2025 - Dec 2030", "2025-01", "present"),  # a future end stops today
    ],
)
def test_date_formats(dates, start, end):
    (role,) = years_block(f"EXPERIENCE\nDeveloper, Acme ({dates})\n- Java")["roles"]
    assert (role["start"], role["end"]) == (start, end)


@pytest.mark.parametrize("now", ["Present", "Current", "till date"])
def test_open_ended_roles_end_today(now):
    assert years_block(f"EXPERIENCE\nDeveloper, Acme (Nov 2021 - {now})")["total_years"] == pytest.approx(5.0)


def test_overlapping_jobs_are_not_double_counted():
    block = years_block("EXPERIENCE\nDev, A (Jan 2018 - Dec 2021)\nLead, B (Jan 2020 - Dec 2022)\nDev, C (2019 - 2020)")
    assert block["total_years"] == pytest.approx(4.9)  # Jan 2018 - Dec 2022 once


def test_internships_are_counted_separately_never_in_the_total():
    block = years_block("EXPERIENCE\nSoftware Intern, G (Jun 2018 - Dec 2018)\nDeveloper, A (Jan 2019 - Jan 2021)")
    assert (block["total_years"], block["internship_years"]) == (2.0, 0.5)


@pytest.mark.parametrize("dates", ["Jan 2030 - Dec 2031", "Dec 2022 - Jan 2020"])
def test_future_or_backwards_dates_add_no_years(dates):
    block = years_block(f"EXPERIENCE\nDeveloper, Acme ({dates})\n- Java")
    assert (block["total_years"], block["roles"]) == (0, [])
    assert 0 <= scan(JD, f"EXPERIENCE\nDeveloper, Acme ({dates})")["overall"] <= 100


@pytest.mark.parametrize(
    ("dates", "have", "verdict", "row"),
    [("May 2021 - Nov 2025", 4.5, "short", "partial"), ("Nov 2020 - Nov 2025", 5.0, "meets", "met")],
)
def test_five_plus_years_needs_five(dates, have, verdict, row):
    jd = "Java Developer\nRequirements\n- 5+ years of Java development experience\n"
    metrics = scan(jd, f"EXPERIENCE\nDeveloper, Acme ({dates})\n- Java services")
    (line,) = metrics["experience"]["lines"]
    years_row = next(b for b in metrics["bullets"] if b["kind"] == "experience")
    assert (line["have"], line["verdict"], years_row["ai_status"]) == (have, verdict, row)
    assert verdict_for(5, have)[0] == verdict


# Rule 6: company, benefits and equal-opportunity text is not a requirement; nice-to-haves are marked "nice".
ABOUT = "Acme is a fast-growing fintech platform trusted by millions. Our mission is to make payments simple."
BENEFITS = "- Competitive salary and stock options\n- Private health insurance and gym membership"
EEO = (
    "We are an equal opportunity employer and value diversity. We do not discriminate on the basis of race, "
    "religion, color, national origin, gender, sexual orientation, age, marital status, veteran status, or disability."
)
NOISE_WORDS = {"fintech", "mission", "salary", "stock", "insurance", "gym", "employer", "discriminate", "religion"}


@pytest.mark.parametrize(
    "noise",
    [
        f"About us\n{ABOUT}",
        f"Benefits\n{BENEFITS}",
        f"Perks & Benefits:\n{BENEFITS}",
        f"What we offer\n{BENEFITS}",
        f"Equal Opportunity\n{EEO}",
        f"EEO Statement\n{EEO}",
        f"Diversity & Inclusion\n{EEO}",
        EEO,
        "Our culture\nWe value ownership, kindness and remote-first collaboration across time zones.",
    ],
    ids=["about", "benefits", "perks", "offer", "eeo", "eeo-statement", "diversity", "eeo-no-heading", "culture"],
)
def test_jd_noise_is_not_a_requirement(noise):
    requirements = "Requirements\n- Python\n- 3+ years of backend experience\nNice to have\n- Kafka\n"
    for text in (f"Backend Engineer\n{noise}\n{requirements}", f"Backend Engineer\n{requirements}{noise}"):
        rows = scan(text, RESUME)["bullets"]
        assert {(b["terms"][0]["name"], b["importance"]) for b in rows} == {
            ("Python", "must"),
            ("3+ years of backend experience", "must"),
            ("Kafka", "nice"),
        }
        assert not any(word in b["text"].lower() for b in rows for word in NOISE_WORDS)


# Rule 7: odd inputs never crash and score within 0..100.
LONG = (RESUME + "\n") * (50_000 // len(RESUME) + 1)


@pytest.mark.parametrize(
    ("jd", "resume"),
    [
        ("", ""),
        (JD, ""),
        ("", RESUME),
        (" \n\t\n", "\n \n"),
        (JD, LONG),
        (LONG, RESUME),
        (JD, JD),
        ("后端工程师\n要求\n- 5年以上Python经验\n- 熟悉Kubernetes", "张伟\n工作经验\n工程师 (2019 - 至今)\n- Python"),
        ("مهندس برمجيات\nالمتطلبات\n- خبرة 5 سنوات في Python", "أحمد\nالخبرة\nمهندس (2019 - 2024)\n- Python"),
        ("🚀 Rockstar Dev 🚀\n- 🐍 Python 🔥🔥\n- ☸️ Kubernetes", "😀😀😀\n✨ Python ✨ 💯\n" + "🔥" * 3000),
    ],
    ids=["empty", "no-resume", "no-jd", "blank", "long-resume", "long-jd", "same-as-jd", "cjk", "arabic", "emoji"],
)
def test_odd_inputs_score_within_range(jd, resume):
    metrics = scan(jd, resume)
    assert 0 <= metrics["overall"] <= 100
    assert {b["ai_status"] for b in metrics["bullets"]} <= STATUSES
