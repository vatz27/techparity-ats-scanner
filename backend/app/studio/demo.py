"""Demo data for Resume Studio and the Hiring Hub: two resumes for the demo job seeker and three job openings for the
demo admin. Seeded with the other demo data only (SEED_DEMO_DATA=true on an empty database). People are fictional."""

from datetime import date

from sqlalchemy.orm import Session

from app.models import HiringJob, Resume, User, utcnow
from app.studio.catalog import completeness
from app.studio.hiring import html_of, jd_text_of
from app.studio.readiness import ats
from app.studio.rules import PERSONAL_KEYS

SARAH_PERSONAL = {
    "name": "Sarah Chen",
    "headline": "Security Engineer",
    "email": "sarah@cyber.io",
    "phone": "+65 8123 4567",
    "location": "Singapore",
    "website": "",
    "linkedin": "linkedin.com/in/sarah-chen-demo",
    "github": "github.com/sarahchen-demo",
}

SECURITY_RESUME = {
    "domain": "Technology",
    "level": "Experienced",
    "personal": SARAH_PERSONAL,
    "summary": (
        "Security engineer with 7 years protecting cloud platforms for fintech and healthcare companies. I build "
        "detection pipelines, run incident response and harden AWS and Kubernetes estates, and I like turning audit "
        "findings into automated guardrails that engineers barely notice."
    ),
    "experience": [
        {
            "role": "Security Engineer",
            "company": "Northwind Payments",
            "location": "Singapore",
            "start": "2021-03",
            "end": "",
            "current": True,
            "bullets": [
                "Built a SIEM detection pipeline on AWS that cut mean time to detect from 6 hours to 40 minutes",
                "Led incident response for 14 production incidents with full post-incident reviews",
                "Automated IAM least-privilege reviews across 120 AWS accounts with Python and Terraform",
                "Hardened 30 Kubernetes clusters against the CIS benchmark, closing 85% of findings",
            ],
        },
        {
            "role": "Security Analyst",
            "company": "Contoso Health",
            "location": "Singapore",
            "start": "2018-01",
            "end": "2021-02",
            "current": False,
            "bullets": [
                "Ran vulnerability management for 2,000 endpoints and cut critical findings by 60%",
                "Wrote threat models for 9 patient-facing services ahead of HIPAA audits",
                "Trained 150 staff on phishing awareness, halving click-through rates",
            ],
        },
    ],
    "education": [
        {
            "degree": "BSc Computer Science",
            "school": "National University of Singapore",
            "start": "2014",
            "end": "2017",
            "score": "",
        },
    ],
    "skills": [
        "Security",
        "SIEM",
        "Threat Modeling",
        "IAM",
        "AWS",
        "Python",
        "Incident Response",
        "Kubernetes",
        "Terraform",
        "Vulnerability Management",
        "Compliance",
        "Networking",
    ],
    "projects": [],
    "certifications": [
        {"name": "Certified Information Systems Security Professional (CISSP)", "issuer": "ISC2", "year": "2022"}
    ],
    "languages": ["English", "Mandarin"],
    "achievements": [],
}

CLOUD_RESUME = {
    "domain": "Engineering",
    "level": "Experienced",
    "personal": {**SARAH_PERSONAL, "headline": "Cloud Security Engineer"},
    "summary": "Cloud security engineer focused on AWS guardrails and Kubernetes hardening.",
    "experience": [
        {
            "role": "Security Engineer",
            "company": "Northwind Payments",
            "location": "Singapore",
            "start": "2021-03",
            "end": "",
            "current": True,
            "bullets": [
                "Worked on detection rules for cloud logs",
                "Responsible for Kubernetes security reviews",
            ],
        },
    ],
    "education": SECURITY_RESUME["education"],
    "skills": ["AWS", "Kubernetes", "Terraform", "Python", "IAM"],
    "projects": [],
    "certifications": [],
    "languages": ["English"],
    "achievements": [],
}

DEMO_RESUMES = [
    # (title, template, accent, data, open to employers)
    ("Security Engineer — main", "clarity-ats", "#4f46e5", SECURITY_RESUME, True),
    ("Cloud security (draft)", "nimbus", "#0f766e", CLOUD_RESUME, False),
]

DEMO_JOBS = [
    {
        "role": "Backend Engineer, 5+ years Java",
        "client": "Northwind Fintech",
        "country": "India",
        "city": "Bengaluru",
        "status": "Open",
        "expiry_date": date(2026, 12, 31),
        "years": 5,
        "skills": "Java, Spring Boot, Kafka",
        "jd": """We're hiring a Backend Engineer to build our payment APIs.

Responsibilities
- Own payment services end to end, from design to production
- Review code and mentor two developers
- Improve reliability of our Kafka event pipelines

Requirements
- 5+ years of Java
- Spring Boot microservices and REST APIs
- Kafka, PostgreSQL and Docker

Nice to have
- Kubernetes and AWS

Location: Bengaluru, India (hybrid)""",
    },
    {
        "role": "Senior React Developer",
        "client": "Contoso Health",
        "country": "Remote (anywhere)",
        "city": "",
        "status": "In Progress",
        "expiry_date": date(2026, 12, 15),
        "years": 5,
        "skills": "React, TypeScript",
        "jd": """Build the customer dashboard for our patient portal.

Requirements
- 5+ years building web apps with React and TypeScript
- State management with Redux or Zustand
- REST and GraphQL APIs
- Testing with Jest and Playwright

Nice to have
- Next.js and design systems

Location: Remote""",
    },
    {
        "role": "DevOps Engineer (Azure)",
        "client": "Fabrikam Logistics",
        "country": "United Arab Emirates",
        "city": "Dubai",
        "status": "Draft",
        "expiry_date": date(2027, 1, 10),
        "years": 4,
        "skills": "",
        "jd": """Run our Azure platform.
Must have: Azure, Terraform or Bicep, AKS (Kubernetes), Azure DevOps pipelines, monitoring with Prometheus and Grafana.
Rockstar who can work under pressure and wear many hats.
4+ years in DevOps or platform engineering.""",
    },
]


def seed_studio(db: Session, seeker: User, employer: User) -> None:
    now = utcnow()
    for title, template, accent, data, open_ in DEMO_RESUMES:
        data = {**data, "personal": {k: data["personal"].get(k, "") for k in PERSONAL_KEYS}}
        db.add(
            Resume(
                owner_id=seeker.id,
                title=title,
                template_id=template,
                accent=accent,
                font="Inter",
                source="sample",
                data=data,
                ats_score=ats(data)["score"],
                completeness=completeness(data),
                open_to_employers=open_,
                created_at=now,
                updated_at=now,
            )
        )
    for spec in DEMO_JOBS:
        fields = {k: v for k, v in spec.items() if k != "jd"}
        jd_html = html_of(spec["jd"])
        db.add(
            HiringJob(
                owner_id=employer.id,
                **{**fields, "city": fields["city"] or None, "skills": fields["skills"] or None},
                jd_html=jd_html,
                jd_text=jd_text_of(jd_html),
                enhanced=False,
                created_at=now,
                updated_at=now,
            )
        )
    db.commit()
