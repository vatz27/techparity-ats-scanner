"""Second blind eval set ("blind2"), written without looking at the engine, in the format of evals/cases.py.

Synthetic people and fictional companies only. Labels reflect an experienced recruiter's judgement; where two
statuses are defensible both are listed. Every case has split="blind2" so it can be reported separately.
"""

from evals.cases import Case, Check

CASES: list[Case] = [
    Case(
        id="b-react-frontend-uk",
        about="React/TypeScript engineer against a React role; Jest counts for the testing ask",
        jd="""Frontend Engineer (React) - Manchester or remote UK

Tidewell builds scheduling software for physiotherapy clinics.

What you'll do
- Build accessible, fast interfaces in React and TypeScript
- Work with designers to ship new features every sprint
- Improve our component library and Storybook docs

What you'll bring
- 3+ years of professional React experience
- Strong TypeScript
- Experience testing UIs with Jest or Cypress
- Understanding of web accessibility (WCAG)
- Familiarity with GraphQL APIs

Perks: 28 days holiday, flexible hours, learning budget.""",
        resume="""Hannah Brooks
Frontend Developer, Leeds

Skills: React, TypeScript, Redux, Jest, React Testing Library, GraphQL (Apollo), Storybook, Sass

Experience
Frontend Developer, Quillfield Retail (2021 - present)
- Built checkout and account pages in React and TypeScript for a site with 200k monthly users
- Wrote Jest and React Testing Library suites; unit coverage rose from 35% to 80%
- Consumed GraphQL APIs through Apollo Client
- Fixed accessibility audit findings to reach WCAG 2.1 AA on key journeys

Junior Web Developer, Pennine Digital (2019 - 2021)
- Built marketing sites in JavaScript and Sass

Education: BSc Computer Science, University of Sheffield""",
        domain_fit=("same",),
        overall=(68, 98),
        checks=[
            Check("3+ years of professional react", ("met",)),
            Check("strong typescript", ("met",)),
            Check("testing uis with jest or cypress", ("met",)),
            Check("web accessibility", ("met",)),
            Check("graphql apis", ("met",)),
        ],
        split="blind2",
    ),
    Case(
        id="b-android-kotlin-in",
        about="Android developer with Kotlin/Compose against an Android role in Hyderabad",
        jd="""Android Developer - Hyderabad
Experience: 3-5 years

We are a lending app with 4 million installs. You will own features end to end in our Android app.

Requirements:
- 3+ years building Android apps in Kotlin
- Jetpack Compose or XML layouts with MVVM architecture
- Experience with Retrofit and Coroutines
- Room or another local database
- Publishing and maintaining apps on the Play Store
- Firebase Crashlytics or similar crash monitoring

Good to have: CI/CD for mobile, Bluetooth experience""",
        resume="""Karthik Reddy | Android Engineer | Hyderabad
karthik.reddy@example.com

Summary: 4 years of Android development, mostly Kotlin, in fintech and e-commerce.

Experience
Android Engineer - Zipkart Commerce (Jun 2021 - Present)
* Rebuilt the order-tracking flow in Jetpack Compose with MVVM and Hilt
* Networking with Retrofit and Kotlin Coroutines/Flow
* Offline cart stored in Room; reduced crash rate from 1.8% to 0.4% using Firebase Crashlytics
* Released 30+ versions to the Play Store, handled staged rollouts
* Set up GitHub Actions builds for the team

Junior Android Developer - Mintbyte Labs (2020 - 2021)
* Java apps, migrated to Kotlin

B.Tech, Information Technology, JNTU Hyderabad, 2020""",
        domain_fit=("same",),
        overall=(70, 100),
        checks=[
            Check("3+ years building android apps in kotlin", ("met",)),
            Check("jetpack compose or xml layouts", ("met",)),
            Check("retrofit and coroutines", ("met",)),
            Check("room or another local database", ("met",)),
            Check("play store", ("met",)),
            Check("crashlytics or similar", ("met",)),
        ],
        split="blind2",
    ),
    Case(
        id="b-ios-uikit-de",
        about="Objective-C/UIKit iOS developer against a Swift/SwiftUI role; adjacent but modern stack gap",
        jd="""iOS Developer (m/f/d) - Berlin

Your tasks
- Develop new features for our banking app in Swift and SwiftUI
- Write unit and UI tests with XCTest
- Take part in code reviews and release planning

Your profile
- At least 3 years of iOS development
- Very good knowledge of Swift
- Experience with SwiftUI and Combine
- Experience with XCTest
- Good English, German is a plus

We offer a Jobticket, 30 days of vacation and a modern office at Alexanderplatz.""",
        resume="""Markus Weiss
iOS Developer, Munich

Profile
Seven years of iOS development for insurance and travel apps. Mostly Objective-C and UIKit, with Swift 4 modules
added from 2019. Have not yet used SwiftUI or Combine in production, only a weekend tutorial project.

Experience
Senior iOS Developer, Alpenreise GmbH (2018 - present)
- Maintains a UIKit travel booking app with 1M downloads
- Wrote XCTest unit tests and snapshot tests for the booking flow
- Introduced Swift for new screens and migrated the networking layer

iOS Developer, Versicura AG (2016 - 2018)
- Objective-C screens for an insurance claims app

Languages: German (native), English (fluent)""",
        domain_fit=("same",),
        overall=(45, 75),
        checks=[
            Check("3 years of ios development", ("met",)),
            Check("knowledge of swift", ("met", "partial")),
            Check("swiftui and combine", ("partial", "missing")),
            Check("xctest", ("met",)),
            Check("good english", ("met",)),
        ],
        split="blind2",
    ),
    Case(
        id="b-data-engineer-sg",
        about="Data engineer with Airflow/Spark/BigQuery against a data platform role; BigQuery counts for warehouse",
        jd="""Data Engineer - Singapore

You will build and run the pipelines that feed analytics and ML at a regional ride-hailing company.

Responsibilities
- Build batch and streaming pipelines for the data lake
- Own data quality checks and alerts
- Support analysts with well modelled tables

Requirements
- 3+ years in data engineering
- Strong SQL and Python
- Experience with Airflow or a similar orchestrator
- Hands-on with Spark
- Cloud data warehouse experience such as Snowflake, Redshift or BigQuery
- Experience with Kafka is a plus

Salary band S$7,000 - 10,000 depending on experience.""",
        resume="""Li Na Chen - Data Engineer
Singapore | linachen@example.com

Experience
Data Engineer, Orchid Mobility (2020 - present)
- Built 60+ Airflow DAGs moving data from Postgres and APIs into BigQuery
- Wrote Spark (PySpark) jobs on Dataproc processing 400 GB a day
- Designed dimensional models in BigQuery used by the analytics team
- Added Great Expectations checks with Slack alerts, cutting bad-data incidents by half
- Consumed Kafka topics for near-real-time events

Data Analyst, Southgate Telecom (2017 - 2020)
- SQL reporting, Python automation

Skills: Python, SQL, Airflow, PySpark, BigQuery, Kafka, dbt, Terraform
Education: B.Eng Computer Engineering, NTU""",
        domain_fit=("same",),
        overall=(70, 100),
        checks=[
            Check("3+ years in data engineering", ("met",)),
            Check("strong sql and python", ("met",)),
            Check("airflow or a similar orchestrator", ("met",)),
            Check("hands-on with spark", ("met",)),
            Check("cloud data warehouse experience", ("met",)),
            Check("kafka", ("met",)),
        ],
        split="blind2",
    ),
    Case(
        id="b-llm-engineer-us",
        about="Classical ML engineer with no LLM work against an LLM application role",
        jd="""Machine Learning Engineer, LLM Applications (Remote, US)

Fernwood Health is building a clinical documentation assistant.

What you'll do
- Design retrieval-augmented generation pipelines over clinical notes
- Evaluate model outputs with automated and human review
- Ship inference services in Python on AWS

What you'll bring
- 3+ years of applied ML engineering
- Hands-on experience with LLM APIs and prompt design
- Experience building RAG with a vector database
- Strong Python
- Experience deploying models on AWS
- Familiarity with HIPAA constraints is a plus""",
        resume="""Daniel Okafor
Machine Learning Engineer | Austin, TX

Summary
5 years building classical ML models for retail demand forecasting and churn prediction.

Experience
ML Engineer, Brightlane Retail Analytics (2020 - present)
- Trained gradient boosting and LSTM forecasting models in Python (scikit-learn, XGBoost, PyTorch)
- Deployed models as FastAPI services on AWS SageMaker and ECS
- Built feature pipelines in Spark and monitored drift with custom dashboards
- Ran A/B tests on recommendation changes

Education: MS Statistics, University of Texas

Side learning: completed an online course on large language models and built a toy chatbot with the OpenAI API
over a PDF.""",
        domain_fit=("same", "adjacent"),
        overall=(35, 65),
        checks=[
            Check("3+ years of applied ml", ("met",)),
            Check("llm apis and prompt design", ("partial", "missing")),
            Check("rag with a vector database", ("partial", "missing")),
            Check("strong python", ("met",)),
            Check("deploying models on aws", ("met",)),
            Check("hipaa", ("missing",)),
        ],
        split="blind2",
    ),
    Case(
        id="b-sre-uae",
        about="SRE with GKE/Terraform/Prometheus against a Dubai SRE role",
        jd="""Site Reliability Engineer - Dubai

Noor Commerce runs a marketplace serving the GCC. We are hiring an SRE to keep checkout fast and available.

Your responsibilities
* Define and track SLOs; run blameless post-mortems
* Automate infrastructure with Terraform
* Improve observability and alerting
* Be part of an on-call rotation

Requirements
* 4+ years in SRE, DevOps or production engineering
* Kubernetes in production
* Infrastructure as code with Terraform or Pulumi
* Monitoring with Prometheus and Grafana or similar
* Scripting in Python or Go

Benefits: tax-free salary, annual flight allowance, health insurance for family.""",
        resume="""Omar Haddad | SRE | Dubai, UAE

6 years in infrastructure. Lead on reliability for a fintech wallet app.

Experience
Senior SRE, PayPulse (2019 - present)
- Run 40+ services on Kubernetes (GKE) with Helm and Argo CD
- All infrastructure written in Terraform; modules reused by 6 teams
- Built Prometheus, Grafana and Alertmanager stack; defined SLOs for 12 services
- Automation scripts in Python and Go
- Weekly on-call; wrote 20 post-incident reviews
Systems Administrator, Gulf Datalink (2016 - 2019)
- Linux servers, Nagios monitoring

BSc Information Systems, American University of Sharjah""",
        domain_fit=("same",),
        overall=(72, 100),
        checks=[
            Check("4+ years in sre", ("met",)),
            Check("kubernetes in production", ("met",)),
            Check("terraform or pulumi", ("met",)),
            Check("prometheus and grafana", ("met",)),
            Check("python or go", ("met",)),
            Check("on-call rotation", ("met",)),
        ],
        split="blind2",
    ),
    Case(
        id="b-devops-fresher-in",
        about="Fresher with a DevOps course and one lab project against a 2-3 year DevOps role",
        jd="""DevOps Engineer - Pune
Experience: 2-4 years

We are a SaaS company for school management. Join a team of 4 who run everything on AWS.

Key responsibilities:
- Maintain CI/CD pipelines in Jenkins
- Manage AWS infrastructure (EC2, RDS, S3)
- Containerise applications with Docker
- Monitor systems and respond to incidents

Required skills:
- 2+ years of hands-on DevOps experience
- Strong knowledge of AWS
- Jenkins or GitLab CI
- Docker and basic Kubernetes
- Linux administration and Bash scripting""",
        resume="""Sneha Kulkarni
Pune | sneha.k@example.com

Objective: Fresh graduate looking for an entry-level DevOps role.

Education
B.E. Computer Engineering, Savitribai Phule Pune University, 2025 (CGPA 8.4)

Certifications
AWS Certified Cloud Practitioner (2025)
DevOps with Docker and Kubernetes - Udemy course

Projects
- Deployed a Flask app on an EC2 instance with Docker, with a Jenkins pipeline built for the college lab
- Wrote Bash scripts to back up a MySQL database to S3

Internship
Summer intern, Datawave Solutions (2 months, 2024): helped with Linux server patching and ticket handling

Skills: Linux, Bash, Docker, Jenkins (basic), AWS (EC2, S3), Git""",
        domain_fit=("same",),
        overall=(30, 60),
        checks=[
            Check("2+ years of hands-on devops", ("missing", "partial")),
            Check("strong knowledge of aws", ("partial",)),
            Check("jenkins or gitlab ci", ("met", "partial")),
            Check("docker and basic kubernetes", ("partial",)),
            Check("linux administration and bash", ("partial", "met")),
        ],
        split="blind2",
    ),
    Case(
        id="b-qa-automation-uk",
        about="QA automation engineer with Playwright/API tests against a QA role",
        jd="""QA Automation Engineer - Bristol (hybrid)

About us
Lumenpath is a 120-person company making telehealth software. Quality is owned by the whole team and our
QA engineers sit inside delivery squads.

The role
You will design and maintain automated tests for web and API layers and help the squad decide what to test.

Essential
- 3+ years in software testing, with at least 2 in automation
- Experience with Playwright, Cypress or Selenium
- API testing with Postman or REST Assured
- Writing tests in TypeScript or Java
- Running tests in CI pipelines
- Good communication with developers and product

Desirable: performance testing with k6 or JMeter""",
        resume="""Aisha Rahman
QA Engineer | Bristol

I have spent five years testing web products, the last three mostly automating.

Experience
QA Automation Engineer, Cloudstep Software (2022 - present)
- Built a Playwright suite in TypeScript with 400 tests; flaky rate down to under 2%
- API tests with Postman collections run by Newman in GitHub Actions
- Paired with developers to add contract tests before releases
- Introduced k6 smoke tests on the booking API

Manual QA Tester, Harbourside Media (2020 - 2022)
- Test plans, regression cycles and bug triage in Jira

ISTQB Foundation certified. BSc Software Engineering, UWE Bristol.""",
        domain_fit=("same",),
        overall=(72, 100),
        checks=[
            Check("3+ years in software testing", ("met",)),
            Check("playwright, cypress or selenium", ("met",)),
            Check("postman or rest assured", ("met",)),
            Check("typescript or java", ("met",)),
            Check("ci pipelines", ("met",)),
            Check("k6 or jmeter", ("met",)),
        ],
        split="blind2",
    ),
    Case(
        id="b-mech-engineer-appsec-us",
        about="Mechanical engineer against an application security role; wrong field",
        jd="""Application Security Engineer - Denver, CO

Responsibilities
- Perform threat modelling and secure design reviews
- Run SAST and DAST scans and triage findings with developers
- Lead penetration tests on web and mobile apps
- Own the vulnerability management process

Qualifications
- 4+ years in application security or penetration testing
- Knowledge of the OWASP Top 10
- Experience with Burp Suite
- Ability to read code in Python, Java or JavaScript
- Security certification such as OSCP or CISSP is preferred""",
        resume="""Greg Hollis, PE
Mechanical Design Engineer | Colorado

Summary
Mechanical engineer with 8 years in HVAC equipment design for commercial buildings.

Experience
Senior Design Engineer, Summit Air Systems (2017 - present)
- Designed rooftop units using SolidWorks and ANSYS thermal simulation
- Led design reviews and root-cause analysis of field failures
- Managed prototype testing and compliance with ASHRAE and UL standards

Mechanical Engineer, Front Range Mechanical (2014 - 2017)
- Duct and piping layouts in AutoCAD

Education: BS Mechanical Engineering, Colorado School of Mines
Professional Engineer licence (Colorado)""",
        domain_fit=("different",),
        overall=(0, 28),
        checks=[
            Check("threat modelling", ("missing",)),
            Check("sast and dast", ("missing",)),
            Check("penetration tests", ("missing",)),
            Check("4+ years in application security", ("missing",)),
            Check("owasp top 10", ("missing",)),
            Check("burp suite", ("missing",)),
        ],
        split="blind2",
    ),
    Case(
        id="b-embedded-c-de",
        about="Embedded C engineer with RTOS and CAN against a firmware role",
        jd="""Embedded Software Engineer (m/f/d) - Stuttgart

Your tasks
- Develop firmware in C for automotive control units
- Implement communication stacks over CAN and LIN
- Debug on target hardware with oscilloscope and JTAG
- Create unit tests and document according to ISO 26262 processes

Your profile
- Degree in electrical engineering, computer engineering or similar
- 3 years of experience in embedded C programming
- Experience with an RTOS such as FreeRTOS or AUTOSAR
- Knowledge of CAN bus
- Experience with functional safety is an advantage
- Fluent German and English""",
        resume="""Jonas Keller
Embedded Software Engineer, Stuttgart

Experience
Embedded Software Engineer, Motivo Elektronik GmbH (2020 - present)
Firmware in C for body control units on ARM Cortex-M. Implemented CAN and LIN drivers, used FreeRTOS for task
scheduling, debugged with Lauterbach and an oscilloscope. Wrote unit tests with Unity/CMock and worked in an
ISO 26262 ASIL-B project, producing software safety documentation.

Working student, Bosch Engineering (2018 - 2019)
Test automation for ECU software in Python.

Education
M.Sc. Electrical Engineering, University of Stuttgart (2019)

Languages: German native, English C1""",
        domain_fit=("same",),
        overall=(72, 100),
        checks=[
            Check("degree in electrical engineering", ("met",)),
            Check("3 years of experience in embedded c", ("met",)),
            Check("rtos such as freertos or autosar", ("met",)),
            Check("knowledge of can bus", ("met",)),
            Check("functional safety", ("met",)),
            Check("fluent german and english", ("met",)),
        ],
        split="blind2",
    ),
    Case(
        id="b-support-engineer-in",
        about="Call-centre agent with some SQL against a technical support engineer role; adjacent",
        jd="""Technical Support Engineer - Chennai (night shift, US hours)

You will resolve technical issues raised by customers of our cloud accounting software.

What you will do:
- Troubleshoot application and API issues reported through tickets and chat
- Reproduce bugs and write clear bug reports for engineering
- Write SQL queries to inspect customer data
- Maintain help-centre articles

What you will bring:
- 2+ years in a technical support role for a software product
- Working knowledge of SQL
- Understanding of REST APIs and tools like Postman
- Excellent written English
- Willingness to work US shifts""",
        resume="""Divya Raman
Chennai

Profile: Customer support professional with 3 years in voice and chat support, moving towards technical roles.

Experience
Customer Support Executive, Teleserve BPO (2022 - present)
- Handle 60 chats a day for a US broadband provider; CSAT 92%
- Escalate network issues using the internal ticketing system; wrote 15 knowledge base articles
- Night shift (US hours) for the last 2 years

Skills: Zendesk, basic SQL (SELECT, JOIN - learned through an online course), MS Excel, typing 55 wpm

Education: B.Com, Ethiraj College, 2021""",
        domain_fit=("adjacent", "same"),
        overall=(35, 65),
        checks=[
            Check("technical support role for a software product", ("partial", "missing")),
            Check("working knowledge of sql", ("partial",)),
            Check("rest apis", ("missing", "partial")),
            Check("written english", ("met", "partial")),
            Check("us shifts", ("met",)),
            Check("help-centre articles", ("met", "partial")),
        ],
        split="blind2",
    ),
    Case(
        id="b-nurse-python-ae",
        about="Registered nurse against a Python backend role; wrong field",
        jd="""Python Backend Developer - Abu Dhabi

Our government-backed platform serves 2 million residents. You will build and maintain APIs in Python.

Key responsibilities:
- Develop REST APIs using Django or FastAPI
- Design PostgreSQL schemas and optimise queries
- Write automated tests and participate in code reviews
- Deploy services with Docker

Requirements:
- 3+ years of Python development
- Django or FastAPI
- PostgreSQL
- Docker
- Git and code review practices""",
        resume="""Maria Santos, RN
Registered Nurse | Abu Dhabi

Experienced emergency department nurse (6 years) with triage, trauma and critical care experience.

Experience
Staff Nurse - Emergency, Al Noor Hospital (2019 - present)
- Triage of 40+ patients per shift; first responder in resuscitation
- Mentored 8 new nurses; ran infection control audits
- Used the hospital's electronic records system daily

Staff Nurse, St. Luke's Medical Center, Manila (2017 - 2019)

Licences: DOH Abu Dhabi RN, BLS, ACLS
Education: BSN, University of Santo Tomas""",
        domain_fit=("different",),
        overall=(0, 25),
        checks=[
            Check("3+ years of python", ("missing",)),
            Check("django or fastapi", ("missing",)),
            Check("postgresql", ("missing",)),
            Check("docker", ("missing",)),
            Check("rest apis", ("missing",)),
        ],
        split="blind2",
    ),
    Case(
        id="b-java-returner-gap-us",
        about="Java developer back after a two-year career break against a matching Java role",
        jd="""Software Engineer II - Java (Chicago, hybrid)

Lakeshore Insurance is modernising its claims platform. Our engineers work in small product teams.

Responsibilities
- Develop and maintain Java microservices
- Participate in design and code reviews
- Support production releases

Basic qualifications
- Bachelor's degree in computer science or related field
- 4+ years of Java development experience
- Spring Boot and RESTful services
- Experience with SQL databases
- Experience with AWS or Azure
- Familiarity with Docker

We offer 401(k) match, 3 weeks PTO, and tuition support.""",
        resume="""Rachel Goldman
Chicago, IL

Java Developer with 7 years of experience. Returning to work after a career break (2023-2025) to care for family;
used the time to renew AWS Developer Associate certification and complete a Spring Boot 3 course.

Experience
Software Developer, Prairie Mutual (2016 - 2023)
- Built and maintained Spring Boot REST services for policy servicing in Java 11
- Oracle and PostgreSQL schema and query work
- Migrated two services to AWS ECS using Docker
- Participated in design reviews and on-call releases

Education: BS Computer Science, University of Illinois Chicago""",
        domain_fit=("same",),
        overall=(60, 92),
        checks=[
            Check("bachelor's degree in computer science", ("met",)),
            Check("4+ years of java", ("met",)),
            Check("spring boot and restful", ("met",)),
            Check("sql databases", ("met",)),
            Check("aws or azure", ("met",)),
            Check("docker", ("met",)),
        ],
        split="blind2",
    ),
    Case(
        id="b-data-analyst-sg",
        about="Excel-and-Tableau reporting analyst against a SQL-heavy analytics role with Python",
        jd="""Business Intelligence Analyst - Singapore

You will turn raw data from our e-commerce platform into dashboards and recommendations.

Responsibilities
- Build dashboards in Looker or Tableau
- Write complex SQL on a cloud warehouse
- Run ad-hoc analyses for marketing and operations
- Automate recurring reports with Python

Requirements
- 2-4 years in a BI or analytics role
- Advanced SQL (window functions, CTEs)
- Experience with Tableau, Looker or Power BI
- Python for data analysis (pandas)
- Ability to explain findings to non-technical stakeholders""",
        resume="""Ravi Menon
Reporting Analyst | Singapore

Experience
Reporting Analyst, Harbourline Logistics (2021 - present)
- Weekly and monthly KPI packs in Excel with pivot tables and macros
- Built 12 Tableau dashboards on shipment delays and cost per container
- Wrote SQL against the internal SQL Server reporting database (joins, aggregations, subqueries)
- Presents results to the operations director each month

Operations Executive, Harbourline Logistics (2019 - 2021)

Skills: Excel/VBA, Tableau, SQL Server, some Python (self-taught, basic pandas scripts)
Education: B.Sc. Business Analytics, SMU""",
        domain_fit=("same",),
        overall=(45, 78),
        checks=[
            Check("2-4 years in a bi", ("met",)),
            Check("advanced sql", ("partial", "met")),
            Check("tableau, looker or power bi", ("met",)),
            Check("python for data analysis", ("partial",)),
            Check("non-technical stakeholders", ("met",)),
        ],
        split="blind2",
    ),
    Case(
        id="b-llm-rag-in",
        about="Backend engineer who built a production RAG chatbot against an LLM application role",
        jd="""Generative AI Engineer - Bengaluru (hybrid)
Experience: 3 to 6 years

Join our applied AI team building assistants for enterprise customers.

You will:
- Build RAG and agent workflows on top of LLM APIs
- Evaluate quality, latency and cost of prompts and models
- Productionise services with FastAPI

Must have:
- 3+ years of software or ML engineering in Python
- Hands-on experience with LLM APIs such as OpenAI or Anthropic
- Vector databases such as Pinecone, pgvector or Weaviate
- FastAPI or Flask
- Experience with evaluation of LLM outputs
Nice to have: LangChain, fine-tuning""",
        resume="""Neha Joshi | Software Engineer (AI) | Bengaluru

Experience
Software Engineer, Finlytic AI (Jul 2021 - Present)
- Built a document question-answering assistant for bank customers: PDF chunking, embeddings, pgvector retrieval, and
  answer generation with the OpenAI API
- Wrote a golden-set evaluation harness scoring faithfulness and answer relevance; used it to cut hallucinated
  answers from 14% to 5%
- Served the assistant with FastAPI on AWS, with caching to reduce token cost by 30%
- Used LangChain early on, later replaced with a thin custom orchestration layer

Associate Software Engineer, Ketan Systems (2019 - 2021) - Python/Flask backends

B.Tech Computer Science, VIT, 2019""",
        domain_fit=("same",),
        overall=(72, 100),
        checks=[
            Check("3+ years of software or ml engineering", ("met",)),
            Check("llm apis such as openai or anthropic", ("met",)),
            Check("vector databases such as pinecone", ("met",)),
            Check("fastapi or flask", ("met",)),
            Check("evaluation of llm outputs", ("met",)),
            Check("langchain, fine-tuning", ("met", "partial")),
        ],
        split="blind2",
    ),
    Case(
        id="b-marketer-frontend-us",
        about="Content marketing manager against a frontend developer role; wrong field",
        jd="""Frontend Developer - New York (remote friendly)

Joinly is a small startup building event ticketing tools.

What you'll do
- Build responsive web interfaces in Vue.js
- Turn Figma designs into clean, reusable components
- Work closely with our backend developers on API integrations

What you'll bring
- 2+ years of professional frontend development
- Strong JavaScript (ES6+) and CSS
- Experience with Vue.js or React
- Familiarity with REST APIs
- Git workflow experience""",
        resume="""Chloe Bennett
Content Marketing Manager | New York

Summary
Marketer with 6 years in B2B content and growth, skilled at storytelling, SEO and campaign analytics.

Experience
Content Marketing Manager, Parcelo (2020 - present)
- Grew organic traffic from 20k to 150k monthly visits
- Managed a team of 3 writers and an editorial calendar
- Ran email nurturing campaigns in HubSpot, lifting MQLs by 35%
- Edited landing pages in WordPress and made small HTML tweaks

Marketing Associate, Lumo Software (2017 - 2020)

Skills: SEO, Google Analytics, HubSpot, WordPress, copywriting, basic HTML/CSS
Education: BA English, NYU""",
        domain_fit=("different",),
        overall=(0, 28),
        checks=[
            Check("2+ years of professional frontend", ("missing",)),
            Check("strong javascript", ("missing",)),
            Check("vue.js or react", ("missing",)),
            Check("figma designs", ("missing", "partial")),
            Check("rest apis", ("missing",)),
        ],
        split="blind2",
    ),
    Case(
        id="b-dotnet-wrong-civil-in",
        about="Civil site engineer against a .NET backend role; wrong field",
        jd="""Software Developer - .NET (Noida)

We build ERP software for manufacturing companies.

Roles and responsibilities
- Develop web APIs using C# and ASP.NET Core
- Write stored procedures and queries in SQL Server
- Fix bugs and support releases

Skills required
- 3+ years of experience in C# and .NET
- ASP.NET Core Web API
- SQL Server
- Entity Framework
- Good communication""",
        resume="""Amit Verma
Site Engineer (Civil) | Lucknow

Career objective: To work in a growing company where I can use my engineering skills.

Experience
Site Engineer, Gomti Constructions Pvt Ltd (2019 - present)
- Supervised RCC work for residential buildings up to G+8
- Prepared bar bending schedules and bills of quantities in Excel
- Coordinated with contractors and ensured quality and safety on site
- Used AutoCAD and STAAD.Pro for drawings and structural checks

Education: B.Tech Civil Engineering, AKTU, 2019
Computer skills: MS Office, AutoCAD, STAAD.Pro""",
        domain_fit=("different",),
        overall=(0, 25),
        checks=[
            Check("3+ years of experience in c#", ("missing",)),
            Check("asp.net core web api", ("missing",)),
            Check("sql server", ("missing",)),
            Check("entity framework", ("missing",)),
            Check("good communication", ("met", "partial")),
        ],
        split="blind2",
    ),
    Case(
        id="b-dba-postgres-uk",
        about="Oracle DBA with some Postgres against a PostgreSQL DBA role; transferable but not same",
        jd="""Database Administrator (PostgreSQL) - Edinburgh

You will look after the production databases behind a payments switch processing millions of transactions a day.

Duties
- Manage PostgreSQL clusters including replication and failover
- Tune queries and indexes
- Plan backups and test restores regularly
- Automate routine tasks

Essential skills
- 5+ years as a DBA
- Deep knowledge of PostgreSQL
- Experience of high availability tools such as Patroni
- Linux and shell scripting
- Experience of backup tools such as pgBackRest or Barman""",
        resume="""Callum Ross
Database Administrator | Glasgow

Profile
DBA with 9 years' experience on Oracle and, for the last two years, PostgreSQL.

Experience
Senior DBA, Clydeside Bank (2016 - present)
- Administer 30 Oracle databases (RAC, Data Guard, RMAN backups), tuning slow SQL with AWR
- Since 2023 part of the team migrating reporting databases to PostgreSQL 15; set up streaming replication and
  pg_dump based backups
- Shell scripting on RHEL for patching and housekeeping

DBA, Caledonian Insurance (2014 - 2016)
- Oracle 11g, SQL Server

BSc Computing, Strathclyde""",
        domain_fit=("same",),
        overall=(48, 78),
        checks=[
            Check("5+ years as a dba", ("met",)),
            Check("deep knowledge of postgresql", ("partial",)),
            Check("high availability tools such as patroni", ("partial", "missing")),
            Check("linux and shell scripting", ("met",)),
            Check("pgbackrest or barman", ("partial", "missing")),
        ],
        split="blind2",
    ),
    Case(
        id="b-flutter-rn-uae",
        about="React Native developer against a Flutter role; similar cross-platform but not the same tool",
        jd="""Mobile Developer (Flutter) - Dubai

We are building a super-app for food delivery and payments.

Responsibilities:
- Develop cross-platform mobile apps in Flutter and Dart
- Integrate REST APIs and push notifications
- Publish releases to the App Store and Google Play

Requirements:
- 3 years of mobile development experience
- Hands-on with Flutter and Dart
- State management with Bloc or Provider
- Experience publishing apps to both stores
- Understanding of native Android or iOS is an advantage""",
        resume="""Farah Siddiqui
Mobile Developer | Dubai

Experience
Mobile Developer, Tamer Delivery (2020 - present)
- Built the customer app in React Native with TypeScript for iOS and Android (500k downloads)
- State management with Redux Toolkit
- Integrated REST APIs, Firebase push notifications and Apple Pay
- Own the release process for both App Store and Google Play
- Wrote a few native modules in Kotlin for maps

Frontend Developer, Pixelgate (2018 - 2020)
- React web apps

Skills: React Native, TypeScript, Redux, Kotlin (basic), Firebase
BSc Computer Science, University of Jordan""",
        domain_fit=("same", "adjacent"),
        overall=(48, 78),
        checks=[
            Check("3 years of mobile development", ("met",)),
            Check("flutter and dart", ("partial", "equivalent", "missing")),
            Check("bloc or provider", ("partial", "equivalent", "missing")),
            Check("publishing apps to both stores", ("met",)),
            Check("native android or ios", ("met", "partial")),
        ],
        split="blind2",
    ),
    Case(
        id="b-accountant-uk",
        about="ACCA-qualified accountant against a financial accountant role",
        jd="""Financial Accountant - Leeds

Calderwood Foods is a family-owned manufacturer with 450 staff and sites in Yorkshire and Poland.

Reporting to the Financial Controller, you will own the month-end close and statutory reporting.

Key responsibilities
- Prepare monthly management accounts and balance sheet reconciliations
- Support the annual audit and statutory accounts under FRS 102
- Manage VAT returns and intercompany accounting
- Improve finance processes

About you
- Qualified ACCA, ACA or CIMA
- 3+ years in a financial accounting role
- Strong Excel skills
- Experience with an ERP such as SAP or Dynamics
- Experience with multi-currency reporting

Benefits: 26 days holiday, pension, bonus.""",
        resume="""Priyanka Shah, ACCA
Financial Accountant | Leeds

Experience
Financial Accountant, Wharfedale Packaging Ltd (2020 - present)
- Lead the month-end close in 5 working days; prepare management accounts and balance sheet reconciliations
- Prepared statutory accounts under FRS 102 and handled audit queries with the external auditor
- Prepare quarterly VAT returns; intercompany postings with the Irish subsidiary in EUR
- Advanced Excel (pivot tables, XLOOKUP, Power Query); SAP Business One user

Senior Accounts Assistant, Ings & Co Chartered Accountants (2017 - 2020)

ACCA qualified 2020. BA Accounting and Finance, University of Leeds.""",
        domain_fit=("same",),
        overall=(72, 100),
        checks=[
            Check("qualified acca, aca or cima", ("met",)),
            Check("3+ years in a financial accounting role", ("met",)),
            Check("strong excel skills", ("met",)),
            Check("erp such as sap or dynamics", ("met",)),
            Check("multi-currency reporting", ("met", "partial")),
            Check("frs 102", ("met",)),
        ],
        split="blind2",
    ),
    Case(
        id="b-hrbp-sg",
        about="HR generalist/recruiter against an HR business partner role needing ER and org design experience",
        jd="""HR Business Partner - Singapore

Vantara is a 900-person logistics technology company.

As HRBP for our engineering and product groups you will advise leaders on people matters.

Responsibilities
- Partner with senior leaders on workforce planning and organisation design
- Handle employee relations cases including investigations
- Run performance and calibration cycles
- Use people analytics to advise on retention

Requirements
- 6+ years in HR with at least 3 as an HR business partner
- Strong knowledge of Singapore employment law
- Experience handling employee relations and investigations
- Experience with HRIS such as Workday
- Degree in HR, business or related field""",
        resume="""Melissa Ong
Senior HR Executive | Singapore

HR professional with 7 years across recruitment, onboarding and HR operations in Singapore.

Experience
Senior HR Executive, Jurong Tech Components (2019 - present)
- Full-cycle hiring for 120 hires a year; onboarding and probation reviews
- Maintain employee records in Workday; payroll inputs; MOM work pass submissions
- Support the HR manager on performance review cycles
- Handled routine grievances with guidance from the HR manager

HR Executive, Nanyang Retail Group (2017 - 2019)

BBA Human Resource Management, SIM""",
        domain_fit=("same",),
        overall=(38, 68),
        checks=[
            Check("6+ years in hr", ("met",)),
            Check("3 as an hr business partner", ("missing", "partial")),
            Check("singapore employment law", ("partial",)),
            Check("employee relations and investigations", ("partial", "missing")),
            Check("hris such as workday", ("met",)),
            Check("degree in hr", ("met",)),
        ],
        split="blind2",
    ),
    Case(
        id="b-saas-sales-us",
        about="B2B SaaS account executive with quota attainment against an AE role",
        jd="""Account Executive, Mid-Market - Austin, TX

Fleetly sells route-planning software to delivery businesses. You will own the full sales cycle with
companies of 200-2,000 employees.

What you'll do
- Run discovery calls and product demos
- Build and manage your own pipeline in Salesforce
- Negotiate and close deals of $30k - $120k ACV

What you'll bring
- 3+ years closing B2B SaaS deals
- Track record of meeting or exceeding quota
- Experience with Salesforce
- Comfortable selling to operations and finance leaders
- Bachelor's degree preferred

OTE $160k - $200k, equity, full medical.""",
        resume="""Tyler Brooks
Account Executive | Dallas, TX

Experience
Account Executive, Mid-Market - Stackhaven (2021 - present)
- Closed $1.4M new ARR in FY24 against a $1.1M quota (127%); President's Club 2023
- Sold workflow software to operations and finance leaders at 300-1500 employee companies
- Average deal size $65k; managed pipeline in Salesforce and Outreach
- Ran 8+ demos a week

Sales Development Rep, Stackhaven (2019 - 2021)
- Booked 25 meetings a month, promoted in 18 months

BBA Marketing, Texas Tech University""",
        domain_fit=("same",),
        overall=(75, 100),
        checks=[
            Check("3+ years closing b2b saas", ("met",)),
            Check("meeting or exceeding quota", ("met",)),
            Check("experience with salesforce", ("met",)),
            Check("operations and finance leaders", ("met",)),
            Check("bachelor's degree", ("met",)),
        ],
        split="blind2",
    ),
    Case(
        id="b-digital-marketing-in",
        about="Performance marketer with Google and Meta ads against a digital marketing manager role",
        jd="""Digital Marketing Manager - Mumbai
Experience: 4-7 years

Our D2C skincare brand has 60 crore annual revenue and a growing online presence. We need someone who can
own acquisition across paid and organic channels.

Responsibilities:
- Plan and manage paid campaigns on Google Ads and Meta
- Drive SEO and content strategy with the content team
- Track ROAS and CAC and report weekly

Requirements:
- 4+ years in digital marketing for a consumer brand
- Hands-on with Google Ads and Meta Ads Manager
- Working knowledge of SEO tools such as SEMrush or Ahrefs
- Google Analytics (GA4)
- Experience managing an agency or a small team""",
        resume="""Ishita Mehta | Digital Marketing Manager | Mumbai

Summary: 6 years in performance marketing for fashion and beauty D2C brands.

Experience
Digital Marketing Manager, Glowcraft Beauty (2020 - present)
- Manage a monthly paid budget of Rs 40 lakh across Google Ads and Meta; improved ROAS from 2.8 to 4.1
- Led SEO with SEMrush keyword research; organic sessions up 70% in a year
- Weekly dashboards in GA4 and Looker Studio on CAC, ROAS and conversion
- Manage two executives and an external performance agency

Digital Marketing Executive, Threadline Fashion (2018 - 2020)

MBA Marketing, NMIMS Mumbai""",
        domain_fit=("same",),
        overall=(72, 100),
        checks=[
            Check("4+ years in digital marketing", ("met",)),
            Check("google ads and meta ads manager", ("met",)),
            Check("seo tools such as semrush or ahrefs", ("met",)),
            Check("google analytics (ga4)", ("met",)),
            Check("managing an agency or a small team", ("met",)),
        ],
        split="blind2",
    ),
    Case(
        id="b-icu-nurse-uk",
        about="ICU nurse with NMC registration against an ICU staff nurse post",
        jd="""Registered Nurse - Intensive Care Unit (Band 5/6)
Bayview Teaching Hospital NHS Trust, London

We are looking for compassionate ICU nurses to join our 24-bed unit.

Essential criteria
- Current NMC registration
- Minimum 2 years of post-registration experience in critical care
- Competence in ventilator and invasive monitoring management
- Intermediate life support (ILS) or ALS certification
- Ability to work 12-hour shifts including nights and weekends

Desirable: critical care course (e.g. Step 1 competencies), mentoring experience

We offer relocation support and a full development programme.""",
        resume="""Grace Mutasa, RN
Critical Care Nurse | London

Registered nurse (NMC PIN registered, renewed 2025) with 5 years in adult intensive care.

Experience
Staff Nurse - ICU, Northgate General Hospital (2020 - present)
- Look after ventilated and sedated patients on 1:1 and 1:2 ratios; manage arterial lines and CVP monitoring
- Complete Step 1 critical care competencies in 2021
- Mentor student nurses on placement
- Work rotating 12-hour shifts, including nights and weekends

Staff Nurse - Surgical ward (2018 - 2020)

Certificates: ILS (valid to 2027), BLS. BSc Adult Nursing, University of Zimbabwe; UK registration via NMC.""",
        domain_fit=("same",),
        overall=(75, 100),
        checks=[
            Check("current nmc registration", ("met",)),
            Check("2 years of post-registration", ("met",)),
            Check("ventilator and invasive monitoring", ("met",)),
            Check("intermediate life support", ("met",)),
            Check("12-hour shifts", ("met",)),
            Check("critical care course", ("met",)),
        ],
        split="blind2",
    ),
    Case(
        id="b-teacher-uae",
        about="Primary-school teacher against a secondary mathematics post; related but different level and subject",
        jd="""Secondary Mathematics Teacher - Sharjah

An international school following the British curriculum is seeking a mathematics teacher for Years 7-11.

Responsibilities
- Plan and teach mathematics to Key Stage 3 and IGCSE
- Track student progress and report to parents
- Contribute to the school's extra-curricular programme

Requirements
- Bachelor's degree in mathematics or a related subject
- Recognised teaching qualification (PGCE or equivalent)
- 2+ years teaching secondary mathematics
- Experience of the IGCSE curriculum
- Excellent classroom management

Package: tax-free salary, housing allowance, return flights, tuition for two children.""",
        resume="""Ellie Marsh
Primary School Teacher | Manchester, UK

Qualified teacher with 6 years in Years 3-6 classrooms; maths subject leader for the last 3 years.

Experience
Class Teacher and Maths Lead, Oakfield Primary (2019 - present)
- Teach all subjects to Year 5; lead maths planning across KS2 and run the maths intervention groups
- Raised the percentage meeting expected standard in maths from 68% to 82%
- Parents' evenings, termly reports and pupil progress tracking
- Run the school's chess club

Education: PGCE Primary (2019), BA Education Studies, Manchester Metropolitan University""",
        domain_fit=("same", "adjacent"),
        overall=(35, 65),
        checks=[
            Check("bachelor's degree in mathematics", ("partial", "missing")),
            Check("teaching qualification", ("met", "partial")),
            Check("teaching secondary mathematics", ("missing", "partial")),
            Check("igcse curriculum", ("missing",)),
            Check("classroom management", ("met",)),
            Check("extra-curricular", ("met", "partial")),
        ],
        split="blind2",
    ),
    Case(
        id="b-logistics-planner-de",
        about="Supply chain planner with SAP and transport planning against a logistics planner role",
        jd="""Logistics Planner (m/f/d) - Hamburg

Your tasks
- Plan and monitor inbound and outbound transport with our carrier partners
- Optimise delivery routes and warehouse capacity
- Maintain master data and shipment documents in SAP
- Prepare weekly KPI reports on on-time delivery

Your profile
- Completed vocational training or degree in logistics or supply chain management
- 2 years of experience in transport planning
- Good knowledge of SAP (MM or SD)
- Strong Excel skills
- Fluent English, good German

We offer flexible working hours, 30 days of vacation and a company pension scheme.""",
        resume="""Anna Hoffmann
Disponentin / Logistics Planner, Hamburg

Experience
Transport Planner, Nordhafen Spedition GmbH (2021 - present)
Plan 60 daily shipments across road freight carriers; monitor delivery status and handle delays; maintain shipment
documents and master data in SAP SD; weekly on-time delivery report in Excel (pivot tables, Power Query).
Reduced empty runs by 9% through route consolidation.

Logistics Clerk, Elbe Lager & Logistik (2019 - 2021)
Warehouse booking, goods receipt in SAP MM.

Education
Ausbildung zur Kauffrau fuer Spedition und Logistikdienstleistung (2019)
Languages: German (native), English (fluent)""",
        domain_fit=("same",),
        overall=(72, 100),
        checks=[
            Check("vocational training or degree in logistics", ("met",)),
            Check("2 years of experience in transport planning", ("met",)),
            Check("knowledge of sap", ("met",)),
            Check("strong excel skills", ("met",)),
            Check("fluent english, good german", ("met",)),
            Check("warehouse capacity", ("partial", "met")),
        ],
        split="blind2",
    ),
    Case(
        id="b-hotel-fb-manager-sg",
        about="Restaurant supervisor against a hotel F&B manager role; step up in scope and no hotel or P&L experience",
        jd="""Food & Beverage Manager - Singapore (5-star hotel)

Oversee three restaurants and in-room dining in a 400-room hotel.

Responsibilities
- Lead a team of 60 across restaurants and banquets
- Manage the F&B budget, cost control and P&L
- Ensure service standards and handle guest feedback
- Plan menus and promotions with the executive chef

Requirements
- 5+ years in F&B operations, with 2 in a managerial role in a hotel
- Experience managing departmental budgets
- Strong guest service skills
- Knowledge of food safety standards (HACCP)
- Opera or similar hospitality system experience""",
        resume="""Rohit Sharma
Restaurant Supervisor | Singapore

Experience
Restaurant Supervisor, Marina Bistro Group (2020 - present)
- Supervise a team of 12 servers at a 150-seat restaurant; schedule shifts and train new hires
- Resolve guest complaints; guest satisfaction up from 4.1 to 4.5 on Google reviews
- Track daily wastage and stock counts; HACCP certified
- Use the Lightspeed POS system

Senior Waiter, Grand Pearl Hotel (2017 - 2020)
- Banquet and fine-dining service

Diploma in Hospitality Management, Temasek Polytechnic""",
        domain_fit=("same",),
        overall=(35, 65),
        checks=[
            Check("5+ years in f&b operations", ("met", "partial")),
            Check("managerial role in a hotel", ("missing", "partial")),
            Check("managing departmental budgets", ("missing", "partial")),
            Check("guest service skills", ("met",)),
            Check("haccp", ("met",)),
            Check("opera or similar", ("equivalent", "partial", "missing")),
        ],
        split="blind2",
    ),
    Case(
        id="b-accountant-ux-designer-us",
        about="Accountant against a UX designer role; wrong field",
        jd="""Product Designer (UX/UI) - San Francisco

We make budgeting tools for freelancers. You will design flows from research to final UI.

What you will do
- Conduct user interviews and usability tests
- Create wireframes and prototypes in Figma
- Partner with engineers on implementation

Requirements
- 3+ years of product design experience
- A portfolio demonstrating end-to-end UX work
- Proficiency in Figma
- Experience running user research
- Knowledge of design systems""",
        resume="""Susan Park, CPA
Senior Accountant | San Jose, CA

Experience
Senior Accountant, Redwood Hardware Inc. (2018 - present)
- Month-end close, accruals and general ledger review for a $40M company
- Prepared 1099s and sales tax filings; coordinated annual audit
- Built Excel models for budgeting and variance analysis
- Implemented NetSuite approval workflows

Staff Accountant, Baylands CPA Group (2015 - 2018)

CPA (California). BS Accounting, San Jose State University""",
        domain_fit=("different",),
        overall=(0, 25),
        checks=[
            Check("3+ years of product design", ("missing",)),
            Check("portfolio demonstrating", ("missing",)),
            Check("proficiency in figma", ("missing",)),
            Check("user research", ("missing",)),
            Check("design systems", ("missing",)),
            Check("wireframes and prototypes", ("missing",)),
        ],
        split="blind2",
    ),
    Case(
        id="b-lawyer-litigator-uk",
        about="Litigation solicitor against a corporate/M&A role; same profession, different practice area",
        jd="""Corporate Solicitor, 3-5 PQE - London

A mid-sized firm with a growing mid-market M&A practice.

Your work
- Act on share and asset purchases, private equity investments and joint ventures
- Draft and negotiate transaction documents
- Run due diligence exercises and manage junior colleagues
- Contribute to business development

Requirements
- Qualified solicitor in England and Wales with 3-5 years PQE
- Experience of private M&A transactions
- Experience of drafting SPAs and disclosure letters
- Excellent drafting skills
- Commercial awareness and client-facing skills""",
        resume="""James Whitcombe
Solicitor (Litigation), 4 years PQE | London

Experience
Associate, Dispute Resolution - Marlowe & Pryce LLP (2021 - present)
- Run commercial contract and shareholder dispute cases for mid-sized clients, from pre-action letters to trial
- Drafted claim forms, witness statements and settlement agreements
- Supervise two trainees and a paralegal
- Assisted the corporate team on one disclosure exercise during a share sale

Trainee Solicitor, Marlowe & Pryce LLP (2019 - 2021) - included a six-month corporate seat

Admitted as a solicitor in England and Wales (2021). LLB, King's College London""",
        domain_fit=("same", "adjacent"),
        overall=(38, 68),
        checks=[
            Check("qualified solicitor in england and wales", ("met",)),
            Check("private m&a transactions", ("partial", "missing")),
            Check("spas and disclosure letters", ("partial", "missing")),
            Check("excellent drafting skills", ("met", "partial")),
            Check("client-facing skills", ("met",)),
            Check("due diligence", ("partial", "missing")),
        ],
        split="blind2",
    ),
    Case(
        id="b-production-engineer-in",
        about="Manufacturing engineer with lean and CNC experience against a production engineer role in Pune",
        jd="""Production Engineer - Pune (Chakan)
Experience: 3-6 years

Leading auto component manufacturer is hiring a production engineer for its machining line.

Responsibilities:
- Plan daily production and achieve output, quality and safety targets
- Reduce cycle time and scrap through Kaizen and 5S
- Handle CNC machine breakdowns together with maintenance
- Prepare shift production reports

Qualification and skills:
- B.E./Diploma in Mechanical or Production Engineering
- 3+ years in machining or auto components manufacturing
- Knowledge of CNC operations
- Lean manufacturing tools like 5S, Kaizen, TPM
- Basic knowledge of quality systems IATF 16949""",
        resume="""Sandeep Patil
Production Engineer | Pune

Experience
Production Engineer, Bharat Precision Components Pvt Ltd, Chakan (2019 - present)
- Run a 3-shift machining line of 14 CNC and VMC machines producing gear blanks for passenger cars
- Cut cycle time of a key part by 12% and scrap from 2.1% to 1.2% through Kaizen events and 5S audits
- Worked with maintenance on breakdowns; contributed to a TPM rollout
- Daily production and downtime reports; participated in IATF 16949 audits

Trainee Engineer, Mahindra supplier plant (2018-2019)

B.E. Mechanical Engineering, COEP Pune, 2018""",
        domain_fit=("same",),
        overall=(75, 100),
        checks=[
            Check("mechanical or production engineering", ("met",)),
            Check("3+ years in machining", ("met",)),
            Check("cnc operations", ("met",)),
            Check("5s, kaizen, tpm", ("met",)),
            Check("iatf 16949", ("met", "partial")),
            Check("production reports", ("met",)),
        ],
        split="blind2",
    ),
    Case(
        id="b-nurse-sales-exec-us",
        about="Hospital nurse against a medical device sales role; clinical knowledge helps but no sales",
        jd="""Medical Device Sales Representative - Phoenix, AZ

We sell surgical stapling systems to hospitals across the Southwest. You will carry a $1.5M quota.

Responsibilities
- Manage and grow accounts across hospitals and surgery centres
- Support surgeons in the operating room during procedures
- Prospect and close new business

Requirements
- 2+ years of B2B sales experience, preferably in medical devices
- Proven record of achieving quota
- Ability to understand clinical procedures
- Willingness to travel 50% of the time
- Bachelor's degree required""",
        resume="""Kayla Dunn, BSN, RN
Operating Room Nurse | Phoenix, AZ

Experience
Circulating and Scrub Nurse, Desert Springs Medical Center (2018 - present)
- Assisted in 400+ general and orthopaedic surgeries per year; set up and handled surgical stapling and
  energy devices
- Trained new nurses on new equipment in-services run by device representatives
- Charge nurse on evenings

Med-Surg Nurse, Valley Health (2016 - 2018)

Education: BSN, Arizona State University""",
        domain_fit=("adjacent", "different"),
        overall=(10, 40),
        checks=[
            Check("b2b sales experience", ("missing",)),
            Check("achieving quota", ("missing",)),
            Check("clinical procedures", ("met",)),
            Check("travel 50%", ("partial", "missing", "met")),
            Check("bachelor's degree required", ("met",)),
            Check("support surgeons in the operating room", ("met", "partial")),
        ],
        split="blind2",
    ),
    Case(
        id="b-chef-fpa-sg",
        about="Chef against a financial planning and analysis role; wrong field",
        jd="""FP&A Analyst - Singapore

Join our finance team supporting a regional retail business.

Responsibilities
- Prepare monthly forecasts and variance reports
- Build financial models for new store openings
- Work with budget owners across countries

Requirements
- 3+ years in FP&A or financial analysis
- Strong financial modelling skills in Excel
- Degree in finance, accounting or economics
- Familiarity with an ERP or Hyperion/Anaplan
- Strong presentation skills""",
        resume="""Marco Bianchi
Sous Chef | Singapore

Experience
Sous Chef, Trattoria Verde (2019 - present)
- Run the pass for a 120-cover Italian restaurant; manage kitchen team of 9
- Plan menus and order from suppliers, keeping food cost at 29%
- Train staff on HACCP and allergen procedures

Chef de Partie, Hotel Villa Serena, Milan (2015 - 2019)

Diploma, Istituto Alberghiero, Milan
Languages: Italian, English""",
        domain_fit=("different",),
        overall=(0, 25),
        checks=[
            Check("3+ years in fp&a", ("missing",)),
            Check("financial modelling skills", ("missing",)),
            Check("degree in finance", ("missing",)),
            Check("hyperion/anaplan", ("missing",)),
            Check("forecasts and variance reports", ("missing",)),
        ],
        split="blind2",
    ),
]
