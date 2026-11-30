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
# The demo job seeker (Application Hub, Resume builder).
DEMO_SEEKER_EMAIL = "sarah@cyber.io"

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
        "email": DEMO_SEEKER_EMAIL,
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

# Talent Match demo pool: fictional people (example.com emails) in the demo admin's own pool.
DEMO_CANDIDATES = [
    (
        "priya_nair_architect.txt",
        """Priya Nair
Solution Architect | priya.nair@example.com

SUMMARY
Solution architect with 11 years designing cloud-native platforms on Azure and AWS.

EXPERIENCE
Solution Architect, Fabrikam Cloud (2018 - Present)
- Designed event-driven microservices with Kafka and REST APIs for 40 product teams
- Ran production workloads on Kubernetes and Docker, with Terraform for every environment
- Built CI/CD pipelines in GitHub Actions and Azure DevOps
- Set up observability with Prometheus and Grafana and defined SLOs
- Mentored 8 engineers and owned the technical roadmap with stakeholders

Senior Developer, Tailspin Systems (2013 - 2018)
- Built .NET and Node.js services on PostgreSQL and Cosmos DB
- Secured APIs with OAuth 2.0 and SSO

SKILLS
Azure, AWS, Kubernetes, Docker, Terraform, Kafka, React, TypeScript, .NET, Node.js, PostgreSQL
""",
    ),
    (
        "marco_silva_java.txt",
        """Marco Silva
Senior Java Developer | marco.silva@example.com

EXPERIENCE
Senior Java Developer, Woodgrove Bank (2017 - Present)
- Built Spring Boot microservices for payments, processing 2M transactions a day
- Moved batch jobs to Kafka streams and cut settlement time by 30%
- Deployed services to OpenShift with Jenkins pipelines

Java Developer, Litware (2014 - 2017)
- Maintained Hibernate and Oracle based claims services

SKILLS
Java, Spring Boot, Kafka, OpenShift, Jenkins, Oracle, PostgreSQL, REST APIs
""",
    ),
    (
        "lena_fischer_frontend.txt",
        """Lena Fischer
Frontend Developer | lena.fischer@example.com

EXPERIENCE
Frontend Developer, Adatum Retail (2020 - Present)
- Built a React and TypeScript design system used by 12 product teams
- Cut page load time by 45% with code splitting and caching
- Wrote component tests with Jest and Playwright

Web Developer, Proseware (2018 - 2020)
- Built responsive sites with JavaScript, HTML and CSS

SKILLS
React, TypeScript, JavaScript, Redux, Jest, Playwright, HTML, CSS
""",
    ),
    (
        "omar_haddad_data.txt",
        """Omar Haddad
Data Engineer | omar.haddad@example.com

EXPERIENCE
Data Engineer, Northwind Analytics (2019 - Present)
- Built Spark and Airflow pipelines loading 3 TB a day into Snowflake
- Streamed events from Kafka into the lakehouse on AWS
- Modelled warehouse tables with dbt and SQL

Analyst, Contoso Retail (2017 - 2019)
- Automated reporting with Python and PostgreSQL

SKILLS
Python, SQL, Spark, Airflow, Kafka, Snowflake, AWS, dbt, PostgreSQL
""",
    ),
    (
        "aisha_bello_junior.txt",
        """Aisha Bello
Junior Software Developer | aisha.bello@example.com

EXPERIENCE
Junior Developer, Blue Yonder Labs (2024 - Present)
- Built REST APIs in Node.js and wrote unit tests
- Fixed bugs in a React dashboard

Software Intern, Wingtip Toys (2023 - 2023)
- Containerised a test service with Docker

PROJECTS
- Personal budgeting app with React, TypeScript and PostgreSQL

SKILLS
JavaScript, TypeScript, Node.js, React, Docker, Git, PostgreSQL
""",
    ),
    (
        "daniel_okafor_career_change.txt",
        """Daniel Okafor
Cloud Engineer (career changer) | daniel.okafor@example.com

SUMMARY
Former secondary school teacher, now a cloud engineer after an AWS certification and a 2-year apprenticeship.

EXPERIENCE
Cloud Engineer Apprentice, Relecloud (2023 - Present)
- Wrote Terraform modules for AWS networking and IAM
- Automated deployments with GitHub Actions
- Supported Kubernetes clusters on call

Mathematics Teacher, Riverside Academy (2012 - 2022)
- Led a department of 5 teachers and ran the timetable system

SKILLS
AWS, Terraform, GitHub Actions, Kubernetes, Linux, Python, Bash
""",
    ),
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
    from app.routers.talent import add_resume  # the router builds on this module's demo data only at runtime

    admin = users[DEMO_ADMIN_EMAIL]
    for file_name, text in DEMO_CANDIDATES:
        add_resume(db, admin, file_name=file_name, origin="Demo", text=text)
    db.commit()
    from app.studio.demo import seed_studio

    # Resume Studio and Hiring Hub: sample resumes for the demo job seeker, job openings for the demo admin.
    seed_studio(db, users[DEMO_SEEKER_EMAIL], admin)
    log.info(
        "Seeded %d demo users, 1 audit with %d versions and %d demo candidates",
        len(users),
        len(audit.versions),
        len(DEMO_CANDIDATES),
    )
