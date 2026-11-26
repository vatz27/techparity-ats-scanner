"""Demo accounts and the enterprise audit history from SRS section 5.2.

Seeded only when SEED_DEMO_DATA=true (dev.sh sets it) and the database is empty. The password is public.
"""

import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Role, User
from app.security import hash_password
from app.services import add_resume_version, create_audit

log = logging.getLogger(__name__)

DEMO_PASSWORD = "password123"
DEMO_ADMIN_EMAIL = "alex.engineer@example.com"

DEMO_USERS = [
    {
        "name": "Alex Mercer",
        "email": DEMO_ADMIN_EMAIL,
        "role": Role.ADMIN,
        "is_active": True,
        "target_role": "Principal Solutions Architect",
    },
    {
        "name": "Sarah Chen",
        "email": "sarah@cyber.io",
        "role": Role.USER,
        "is_active": True,
        "target_role": "Security Engineer",
    },
    {
        "name": "Jane Doe",
        "email": "j.doe@enterprise.com",
        "role": Role.USER,
        "is_active": False,
        "target_role": "Lead DevOps Engineer",
    },
]

SAMPLE_TITLE = "Principal Solutions Architect - Cloud Modernization"

SAMPLE_JD = """Principal Solutions Architect - Cloud Modernization

About the role
You will lead the modernization of our enterprise application estate onto a cloud-native platform.

Requirements
- 10+ years of experience, including 4+ in cloud architecture on Azure or AWS
- Design event-driven microservices with Kafka and REST APIs
- Run production workloads on Kubernetes and Docker
- Manage infrastructure as code with Terraform
- Own CI/CD pipeline automation with GitHub Actions or Azure DevOps
- Build internal platforms with React and TypeScript, and services in .NET or Node.js
- Data platforms on PostgreSQL and Cosmos DB
- Secure systems with OAuth 2.0, SSO and zero trust principles
- Set up observability with Prometheus and Grafana, and define SLOs
- Lead low-code modernization of SharePoint and Power Platform workloads
- Mentoring engineers, stakeholder management and owning the technical roadmap
"""

RESUME_V1 = """Alex Mercer
Senior SharePoint Architect | alex.engineer@example.com

SUMMARY
Enterprise architect with 12 years delivering SharePoint SE and Power Platform solutions for regulated industries.

EXPERIENCE
Lead SharePoint Architect, Contoso Financial (2019 - Present)
- Architected SharePoint Online intranet serving 18,000 users across 14 countries
- Built SPFx web parts in TypeScript integrating line-of-business systems
- Automated approvals with Power Automate, cutting processing time by 40%
- Maintained automated build scripts for release packaging
- Led a team of 6 developers

SharePoint Developer, Northwind Insurance (2014 - 2019)
- Developed WCF services and SQL Server reporting for claims processing
- Migrated on-prem SharePoint farms to SharePoint Online

SKILLS
SharePoint, SPFx, Power Apps, Power Automate, TypeScript, C#, SQL Server, Azure AD
"""

RESUME_V1_1 = RESUME_V1.replace(
    "- Maintained automated build scripts for release packaging",
    "- Moved release packaging from build scripts to Azure DevOps pipelines with automated testing",
).replace(
    "- Led a team of 6 developers",
    "- Led a team of 6 developers and mentored 3 junior engineers",
)

RESUME_V1_2 = RESUME_V1_1.replace(
    "- Developed WCF services and SQL Server reporting for claims processing",
    "- Replaced WCF services with REST APIs on .NET and Azure Functions, owning a 99.9% uptime SLA",
).replace(
    "SKILLS\nSharePoint",
    "SKILLS\nAzure, Docker, OpenShift, SharePoint",
)

SEED_HISTORY = [
    (RESUME_V1_1, "Renamed build scripts to Azure DevOps pipelines; added mentoring"),
    (RESUME_V1_2, "Modernized API section; added container platforms"),
]


def seed_if_empty(db: Session) -> None:
    if db.scalar(select(func.count(User.id))):
        return
    users = {}
    for spec in DEMO_USERS:
        user = User(password_hash=hash_password(DEMO_PASSWORD), **spec)
        db.add(user)
        users[user.email] = user
    db.commit()

    # Demo history uses the free rule engine, so starting the app never spends API credits.
    audit = create_audit(db, users[DEMO_ADMIN_EMAIL], SAMPLE_TITLE, SAMPLE_JD, RESUME_V1, engine="rules")
    for resume_text, note in SEED_HISTORY:
        add_resume_version(db, audit, resume_text, note, engine="rules")
    log.info("Seeded %d demo users and 1 audit with %d versions", len(users), len(audit.versions))
