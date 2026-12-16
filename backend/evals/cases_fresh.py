"""Blind "fresh" eval cases, written without looking at the engine, in the format of evals/cases.py.

Synthetic people and fictional companies only. Labels reflect a recruiter's judgement; where two statuses are
defensible both are listed. Every case has split="fresh" so it can be reported separately from dev and holdout.
"""

from evals.cases import Case, Check

CASES: list[Case] = [
    Case(
        id="f-go-payments-sg",
        about="Senior Go engineer against a Go payments role; GKE should count as Kubernetes",
        jd="""Senior Backend Engineer (Go) - Payments Platform
Location: Singapore (hybrid, 3 days in office)

About the role
Northbeam is a Series C payments company moving money for merchants across Southeast Asia. You will join the
settlement team, which owns the services that reconcile and pay out roughly S$2B a month.

Responsibilities
- Design, build and operate Go services that process settlement files and payout instructions
- Own service reliability: on-call rotation, SLOs and incident reviews
- Review code and mentor two or three mid-level engineers
- Work with product and finance to turn business rules into reliable software

Requirements
- 5+ years of backend software engineering, with at least 3 years in Go
- Strong PostgreSQL skills including indexing and migrations
- Experience with gRPC or other service-to-service APIs
- Hands-on with Kubernetes in production
- Experience with Kafka or a similar event streaming platform
- Bachelor's degree in Computer Science or equivalent practical experience

Nice to have
- Knowledge of bank payout formats such as ISO 20022
- Terraform

What we offer
Competitive salary, ESOP, 18 days annual leave, health and dental cover, and a monthly lunch budget. We are an
equal opportunity employer.""",
        resume="""Wei Jie Tan
Senior Software Engineer - Go, Distributed Systems
Singapore | weijie.tan@example.com

Summary
Backend engineer with 7 years of experience building payment and ledger systems, the last 5 mainly in Go.

Experience
Senior Software Engineer, PayLoop (2021 - Present)
- Built Go services for merchant payouts handling 1.5M transactions a day
- Designed PostgreSQL schemas and zero-downtime migrations for the ledger
- Exposed internal APIs over gRPC and Protobuf; moved batch jobs to Kafka consumers
- Run services on GKE; carried the on-call rotation and led post-incident reviews
- Mentored 3 junior engineers

Software Engineer, Lumen Systems (2018 - 2021)
- Java and Spring services for invoicing; migrated one service to Go

Education
B.Sc. Computer Science, National University of Singapore, 2018""",
        domain_fit=("same",),
        overall=(68, 98),
        checks=[
            Check("at least 3 years in go", ("met",)),
            Check("postgresql", ("met",)),
            Check("grpc", ("met",)),
            Check("kubernetes", ("met", "equivalent")),
            Check("kafka", ("met",)),
            Check("iso 20022", ("missing",)),
            Check("bachelor's degree", ("met",)),
        ],
        split="fresh",
    ),
    Case(
        id="f-java-fintech-uk",
        about="Java 11 / Boot 2 engineer against a Java 17 / Boot 3 role; learning Kafka is not Kafka experience",
        jd="""Java Engineer - Lending Platform (London, hybrid)

Brightcrest is a fast-growing lender serving 400,000 customers. We are a friendly bunch, we have a pet-friendly
office near Moorgate and we do a lot of pizza Fridays.

What you will do
You will build and run the services behind our loan decisioning engine, working in a squad of five engineers
with a product owner and a QA. Expect to ship to production weekly.

Requirements
You should have at least 4 years of commercial Java development. We run Java 17 and are on Spring Boot 3, so
you should be comfortable with modern Java. You will need solid experience with event streaming on Kafka as our
decisioning pipeline is built on it. Cloud experience on AWS (ECS or EKS) is expected. You know how to write
good unit and integration tests with JUnit. Experience with MongoDB is a plus but not essential.

A degree in a numerate subject is preferred.

Benefits
25 days holiday plus bank holidays, pension matching up to 6%, cycle to work scheme, private health.""",
        resume="""Priya Nair
Software Developer

Skills: Java 11, Spring Boot 2, JUnit, Mockito, RabbitMQ, PostgreSQL, Azure, Docker

Experience
Software Developer - Finchley Mutual, London (Mar 2019 - Present)
Maintains the policy administration services in Java 11 and Spring Boot 2.7. Moved batch jobs onto RabbitMQ
queues and wrote JUnit and Mockito suites that took coverage from 40% to 78%. Deploys containers to Azure
App Service through Azure DevOps pipelines. Currently learning Kafka through an internal course; no production
Kafka work yet.

Junior Developer - Helix Software, Leeds (Sep 2017 - Feb 2019)
Built REST endpoints in Java 8 for a retail booking tool.

Education
BSc Mathematics with Computing, University of Leeds, 2017

Interests
Mentors apprentices at a local coding club on Saturdays, runs the team's weekly code-review rota and
enjoys cycling in the Pennines. References are available on request.""",
        domain_fit=("same",),
        overall=(38, 68),
        checks=[
            Check("4 years of commercial java", ("met",)),
            Check("java 17", ("partial", "missing")),
            Check("spring boot 3", ("partial", "missing")),
            Check("kafka", ("missing", "partial")),
            Check("aws", ("equivalent", "partial")),
            Check("junit", ("met",)),
            Check("degree in a numerate subject", ("met", "equivalent")),
        ],
        split="fresh",
    ),
    Case(
        id="f-node-backend-in",
        about="Node.js engineer with several roles under one company line against a Node.js role in Bengaluru",
        jd="""Backend Developer - Node.js (Bengaluru)
Experience: 3 to 6 years

About the role
We are Cartwheel, a D2C commerce enabler. You will own APIs that power our merchant dashboard and checkout.

Responsibilities
- Build and maintain REST APIs in Node.js and TypeScript
- Model data in MongoDB and optimise slow queries
- Add caching with Redis and background jobs with queues
- Containerise services with Docker and deploy to AWS
- Write unit and integration tests and take part in code reviews

Requirements
- 3+ years of professional Node.js experience
- Good knowledge of TypeScript
- Hands-on with MongoDB
- Redis for caching or queues
- Docker and basic AWS (EC2, S3, SQS)
- B.E./B.Tech or MCA

Good to have
- Experience with GraphQL
- Prior start-up experience

Perks: flexible hours, learning allowance, free lunch on office days, health insurance for family.""",
        resume="""Rohit Menon
Bengaluru, India

Zestline Technologies, Bengaluru
Software Engineer II (Jul 2022 - Present)
- Built Node.js and TypeScript APIs for the seller dashboard, 600k requests a day
- Moved reporting data to MongoDB with compound indexes; cut dashboard load from 4s to 1.2s
- Added Redis caching and BullMQ queues for email and invoice jobs
Software Engineer (Jul 2020 - Jun 2022)
- Wrote Express services in JavaScript, then migrated them to TypeScript
- Dockerised services and shipped them to AWS EC2 with S3 for uploads
- Jest unit tests and Supertest integration tests

Education
B.Tech, Information Technology, VIT Vellore, 2020

Skills
Node.js, TypeScript, Express, MongoDB, Redis, Docker, AWS (EC2, S3), Jest

Achievements
Won the internal hackathon in 2023 with a seller-onboarding assistant. Speaks at the monthly engineering
guild and mentors two interns each summer. Open to relocation within India.""",
        domain_fit=("same",),
        overall=(68, 98),
        checks=[
            Check("3+ years of professional node.js", ("met",)),
            Check("knowledge of typescript", ("met",)),
            Check("hands-on with mongodb", ("met",)),
            Check("redis for caching or queues", ("met",)),
            Check("docker and basic aws", ("met",)),
            Check("graphql", ("missing",)),
            Check("b.e./b.tech", ("met",)),
        ],
        split="fresh",
    ),
    Case(
        id="f-python-german-de",
        about="Strong Python/FastAPI engineer who does not meet the German language requirement",
        jd="""Backend Entwickler / Backend Developer (m/w/d) - Berlin

About us
Klarwerk builds invoicing software for German freelancers and small businesses. Our team of 35 sits in
Kreuzberg and works mostly in German with some English.

Your tasks
- Develop and maintain our Python services and public API
- Improve performance of our PostgreSQL queries
- Write asynchronous workers with Celery and RabbitMQ
- Take part in architecture decisions and on-call every sixth week

Your profile
- At least 4 years of professional Python development
- Experience with FastAPI or Django REST framework
- Good knowledge of PostgreSQL
- Fluent German (C1) and good English, because you will talk to customers and our accounting partners
- Experience with Celery or similar task queues
- A degree in computer science or comparable training

We offer 30 days of holiday, a Jobticket, a hybrid setup and a budget for conferences.""",
        resume="""Arjun Deshmukh
Backend Developer
Berlin, Germany (EU Blue Card)

PROFILE
Python developer with 5 years of experience in SaaS companies, now living in Berlin. German level A2, currently
attending evening classes. Fluent English.

EXPERIENCE
Python Developer, Cloudmint (Pune and Berlin) - 2020 to present
* Developed FastAPI services for subscription billing
* Tuned PostgreSQL queries, cutting the slowest report from 40 s to 3 s
* Built Celery workers on Redis for invoice PDF generation
* Added OpenAPI docs and contract tests

EDUCATION
B.E. Computer Engineering, Savitribai Phule Pune University

ADDITIONAL
Open-source contributor to a small Python packaging tool. Mentors two junior developers, speaks at the
local Python meetup in Berlin and is available from the first of next month. Relocated to Germany in 2022
with a Blue Card.""",
        domain_fit=("same",),
        overall=(45, 75),
        checks=[
            Check("4 years of professional python", ("met",)),
            Check("fastapi", ("met",)),
            Check("good knowledge of postgresql", ("met",)),
            Check("fluent german", ("missing", "partial")),
            Check("celery or similar", ("met",)),
            Check("degree in computer science", ("met", "equivalent")),
        ],
        split="fresh",
    ),
    Case(
        id="f-react-frontend-us",
        about="React/TypeScript engineer, no headline, against a React product role",
        jd="""Senior Frontend Engineer, Growth (Remote, US time zones)

Hi! We are Tidepool, a 60-person company building analytics for independent clinics. You will own the
patient-facing booking flow that sees around 200k visits a month.

Responsibilities
- Ship user-facing features in React 18 with TypeScript
- Work with design to build accessible interfaces that meet WCAG 2.1 AA
- Write component tests with React Testing Library and end-to-end tests in Cypress
- Consume GraphQL APIs and help shape the schema
- Keep an eye on Core Web Vitals

Requirements
- 5+ years building production web applications
- Deep React and TypeScript experience
- Practical knowledge of web accessibility
- Experience with GraphQL clients such as Apollo
- Testing with React Testing Library or similar
Nice to have: Next.js, Storybook, experience in healthcare

Compensation range $140k - $170k, equity, 401k match, unlimited PTO.""",
        resume="""Jordan Ellis | Austin, TX | jordan.ellis@example.com

Frontend engineer, 8 years. I like building fast, accessible interfaces and the tooling behind them.

Experience
Lumenly - Senior Frontend Engineer (2020 - Present)
- Lead the React 18 + TypeScript rewrite of the scheduling app used by 90k people
- Audited the app for WCAG 2.1 AA and fixed 120 issues; added axe checks to CI
- Apollo Client with a GraphQL gateway; wrote the pagination conventions
- React Testing Library and Cypress suites; reduced flaky tests by 70%
- Improved LCP from 3.8s to 1.9s with code splitting and image work

Brightfield Media - Frontend Developer (2016 - 2020)
- jQuery to React migration for a news site; Next.js for the marketing pages

Skills: React, TypeScript, Next.js, Apollo, Cypress, Storybook, Jest

BS Computer Science, University of Texas, 2016""",
        domain_fit=("same",),
        overall=(70, 100),
        checks=[
            Check("5+ years building production web", ("met",)),
            Check("react and typescript", ("met",)),
            Check("accessibility", ("met",)),
            Check("apollo", ("met",)),
            Check("testing with react testing library", ("met",)),
            Check("storybook", ("met",)),
            Check("core web vitals", ("met", "equivalent")),
        ],
        split="fresh",
    ),
    Case(
        id="f-vue-vs-react-uk",
        about="Vue engineer against a React role; Vue to React is a partial transfer, Vitest an equivalent of Jest",
        jd="""Front-end Developer (React) - Manchester / hybrid

About the team
Oakhaven Travel is rebuilding its booking site and mobile web experience. We are a team of eight front-end
engineers sitting with design.

The role
You will build new features in React, improve our design system and help us move from JavaScript to TypeScript.

Requirements
- 3+ years of front-end development
- Proficient with React and hooks
- TypeScript in a production codebase
- Unit testing with Jest
- Experience working with a design system or component library in Storybook
- Understanding of responsive design and cross-browser behaviour

Desirable
- Experience with server-side rendering
- Experience with REST APIs

Our benefits include 28 days holiday, a learning budget and a very nice coffee machine.""",
        resume="""Sam Okoye
Front-end Developer, Manchester

Experience
Front-end Developer, Pennine Retail Group, 2020 - present
- Build customer-facing features in Vue 3 with the Composition API and Pinia
- Wrote the team's shared component library, documented in Storybook
- Migrated 40 components from JavaScript to TypeScript
- Unit tests with Vitest and Vue Test Utils
- Responsive layouts tested across Chrome, Safari and Firefox
- Consumed REST APIs; some server-side rendering work with Nuxt

Web Developer, Greenlane Digital, 2018 - 2020
- WordPress themes and landing pages

Side project: a small React dashboard I built last year to learn hooks (not in production).

Education: BA Graphic Design with Web, Manchester Metropolitan University

Interests: accessibility advocacy, volunteer web work for a local food bank, running the Manchester
front-end meetup.""",
        domain_fit=("same",),
        overall=(45, 75),
        checks=[
            Check("3+ years of front-end", ("met",)),
            Check("react and hooks", ("partial",)),
            Check("typescript in a production", ("met", "partial")),
            Check("jest", ("equivalent", "partial")),
            Check("storybook", ("met",)),
            Check("server-side rendering", ("met", "equivalent")),
            Check("rest apis", ("met",)),
        ],
        split="fresh",
    ),
    Case(
        id="f-fullstack-lead-ae",
        about="Full-stack tech lead against a lead role in Dubai",
        jd="""Lead Full-Stack Engineer - Dubai, UAE

Location: Dubai Internet City. Relocation support provided.

About the role
Desert Rose Logistics operates a delivery network across the Gulf and is building a new merchant platform. You
will lead a team of 5 engineers and still write code roughly half of the time.

Responsibilities
- Set technical direction for the web platform and keep delivery predictable
- Hire, coach and review the work of engineers
- Build features across React and Node.js
- Work with the product team on roadmap trade-offs

Requirements
- 8+ years of software engineering, 2+ of them leading a team
- Strong React and Node.js skills
- PostgreSQL data modelling
- Experience designing systems on AWS
- Comfortable running agile ceremonies and writing clear technical specs
- Arabic is a plus

Salary is tax free and includes housing allowance, flights home, health cover and annual bonus.""",
        resume="""Karim Haddad
Engineering Lead
Dubai, UAE

SUMMARY
Hands-on lead with 11 years in software, 4 of them managing a team of 6 engineers. Native Arabic and English
speaker.

EXPERIENCE
Engineering Lead - Souq Connect (2020 to now)
- Lead 6 engineers delivering a React and Node.js merchant portal
- Own technical specs and sprint planning; hired 4 engineers in two years
- Redesigned the PostgreSQL schema for orders, lowering p95 query time by 60%
- Architected the move from a single server to AWS (ECS, RDS, S3)

Senior Developer - Gulf Digital (2014 to 2020)
- Built Node.js APIs and React front ends for retail clients

EDUCATION
B.Eng. Software Engineering, American University of Sharjah

LANGUAGES AND INTERESTS
Arabic (native), English (fluent), French (basic). Mentors graduates through a Dubai tech community and
plays football on weekends. Holds a UAE driving licence and a valid residence visa.""",
        domain_fit=("same",),
        overall=(70, 100),
        checks=[
            Check("8+ years of software engineering", ("met",)),
            Check("hire, coach and review", ("met", "partial")),
            Check("strong react and node.js", ("met",)),
            Check("postgresql", ("met",)),
            Check("aws", ("met",)),
            Check("technical specs", ("met",)),
            Check("arabic", ("met",)),
        ],
        split="fresh",
    ),
    Case(
        id="f-llm-rag-us",
        about="LLM engineer with project sections against an applied LLM role",
        jd="""Applied AI Engineer - LLM Products

Company: Meridian Docs, a 45-person startup that helps legal teams search and summarise contracts. Remote in the US.

What you will own
Take our retrieval-augmented generation pipeline from prototype to a reliable product feature. You will work
directly with our CTO and two ML engineers.

Requirements
- 3+ years of software engineering with Python
- Built and shipped RAG applications to production
- Experience with vector databases such as pgvector, Pinecone or Weaviate
- Practical prompt engineering and LLM evaluation (you can tell us how you measured quality)
- Familiarity with LangChain or LlamaIndex
- Comfortable deploying services with Docker on a major cloud
- MS or BS in Computer Science or a related field

Nice to have: fine-tuning experience, knowledge of legal text, Kubernetes.

We offer equity, a home office stipend, 12 weeks of parental leave and an offsite twice a year.""",
        resume="""Maya Lindgren
Applied AI Engineer | Seattle, WA

PROJECTS
Contract Q&A assistant (Northwind Legal Tech, 2023 - 2024)
Built a RAG system over 80k contracts with pgvector and OpenAI embeddings. Created a 300-question evaluation set and
tracked answer faithfulness, which rose from 71% to 89% after chunking changes.

Support deflection bot (Brightline)
LangChain agent routing tickets to an internal knowledge base; cut escalations by 18%.

EXPERIENCE
Software Engineer, Brightline Software (2020 - 2024)
Python and FastAPI services; deployed to AWS in Docker containers via GitHub Actions.

EDUCATION
MS Computer Science, University of Washington, 2020

SKILLS
Python, FastAPI, LangChain, pgvector, OpenAI API, Docker, AWS, prompt engineering

TALKS
Presented lessons from the contract Q&A assistant at a Seattle AI meetup in 2024 and wrote a public post
on measuring faithfulness in retrieval pipelines. Open to remote work anywhere in the US.""",
        domain_fit=("same",),
        overall=(68, 98),
        checks=[
            Check("3+ years of software engineering", ("met",)),
            Check("rag applications", ("met",)),
            Check("vector databases", ("met",)),
            Check("llm evaluation", ("met",)),
            Check("langchain", ("met",)),
            Check("fine-tuning", ("missing",)),
            Check("docker on a major cloud", ("met",)),
        ],
        split="fresh",
    ),
    Case(
        id="f-llm-junior-fresher-in",
        about="Fresher with internships and a chatbot against a junior LLM role; no vector store, learning Docker",
        jd="""Junior AI Engineer (Generative AI) - Hyderabad
Experience: 0 to 2 years

About the role
We are a services company building GenAI proofs of concept for banks and insurers. You will join a squad of four
and help turn demos into working prototypes.

What you will do
- Build LLM-powered features such as summarisation and question answering
- Create small retrieval pipelines over client documents
- Expose models and prompts as APIs and write basic tests
- Document experiments and share results with the team

Requirements
- B.E./B.Tech/M.Tech in Computer Science, AI or a related field
- Good Python programming skills
- Has built at least one RAG or chatbot prototype using an LLM API
- Working knowledge of a vector database such as FAISS or Chroma
- FastAPI or Flask for building REST APIs
- Familiarity with Docker
- Strong written communication

Perks: cab facility, health insurance, quarterly hackathons, certification reimbursement.""",
        resume="""ANANYA RAO
B.Tech Computer Science (AI & ML), 2025 | Hyderabad | ananya.rao@example.com

INTERNSHIPS
AI Intern, Tessera Labs (Jan 2025 - Jun 2025)
- Built a customer FAQ chatbot using the OpenAI API and prompt templates; served
  it through a Flask API
- Wrote Python scripts to clean 5,000 support tickets for evaluation
Data Science Intern, Orbit Analytics (May 2024 - Jul 2024)
- Built a churn prediction notebook with scikit-learn

PROJECTS
- Resume screening tool: embeddings with sentence-transformers and cosine search over a
  small in-memory list (did not use a vector database)
- Handwritten digit classifier in PyTorch, 98.9% accuracy

SKILLS
Python, Flask, scikit-learn, PyTorch basics, OpenAI API, Git. Learning Docker.

EDUCATION
B.Tech, CSE (AI & ML), Osmania University, 8.4 CGPA""",
        domain_fit=("same",),
        overall=(42, 72),
        checks=[
            Check("b.e./b.tech/m.tech", ("met",)),
            Check("python programming", ("met",)),
            Check("rag or chatbot prototype", ("met",)),
            Check("vector database", ("missing", "partial")),
            Check("fastapi or flask", ("met", "equivalent")),
            Check("familiarity with docker", ("missing", "partial")),
        ],
        split="fresh",
    ),
    Case(
        id="f-data-analyst-sg",
        about="Business data analyst against an analyst role in Singapore",
        jd="""Data Analyst - Commercial Insights (Singapore)

About us
Kopi Kita is a regional food-delivery marketplace with operations in six countries. The analytics team of nine
sits inside the commercial division and supports category, pricing and marketing managers.

Role
You will turn raw order data into insights that change decisions. Expect to run weekly performance reviews, build
dashboards and design experiments with the product team.

Requirements
- 3+ years of experience as a data analyst or business analyst
- Advanced SQL (window functions, CTEs) on a cloud data warehouse
- Dashboarding in Tableau or Power BI
- Python (pandas) for analysis and automation
- Experience designing and reading A/B tests
- Ability to explain findings to non-technical stakeholders
- Degree in statistics, economics, engineering or a related discipline

Nice to have: dbt, Looker, experience in e-commerce or marketplaces.

We offer a hybrid schedule, a 13th month bonus and meal credits.""",
        resume="""Sophia Lim Wen Hui
Data Analyst

Summary
Analyst with 4 years across e-commerce and retail, strongest in SQL and experimentation.

Work history
Shopee-style marketplace "BuyBuddy" - Senior Data Analyst (2022 - present)
 Writes SQL with window functions and CTEs on BigQuery for pricing and promo analysis
 Runs weekly commercial reviews and presents to category managers
 Built 25 dashboards in Tableau used by 80 people
 Designed and analysed 30+ A/B tests; wrote the team's experiment checklist
 Automates reporting with Python and pandas

Crown Retail - Data Analyst (2020 - 2022)
 Excel and Power BI sales reporting for 40 stores

Education
BSc Applied Statistics, Singapore Management University, 2020

Achievements
Won the 2023 company analytics award for a pricing study that added 2.1% margin, and mentors two junior
analysts. Singapore Citizen, available with one month's notice.""",
        domain_fit=("same",),
        overall=(72, 100),
        checks=[
            Check("3+ years of experience as a data analyst", ("met",)),
            Check("advanced sql", ("met",)),
            Check("tableau or power bi", ("met",)),
            Check("python (pandas)", ("met",)),
            Check("a/b tests", ("met",)),
            Check("dbt", ("missing",)),
            Check("degree in statistics", ("met", "equivalent")),
        ],
        split="fresh",
    ),
    Case(
        id="f-analyst-vs-de-uk",
        about="Analytics-leaning analyst against a data engineer role; SQL and BigQuery fit, orchestration missing",
        jd="""Data Engineer - Retail Data Platform (Leeds / remote UK)

Hardwick & Co is a 150-year-old retailer investing in a modern data platform. The platform team is small, so you
will get a lot of ownership.

You will
- Build and maintain batch pipelines that land data from stores and web into our warehouse
- Model clean datasets for analysts using dbt
- Monitor data quality and fix problems quickly
- Support analysts and data scientists with access and tooling

You bring
- 3+ years in data engineering or a closely related role
- Strong SQL and Python
- Experience with a cloud warehouse such as BigQuery, Snowflake or Redshift
- Workflow orchestration with Airflow or similar
- Version control and CI/CD for data projects
- Knowledge of dimensional modelling

Bonus: Spark, streaming with Kafka, Terraform.

We are a Disability Confident employer. Flexible working, 27 days holiday, pension.""",
        resume="""Dev Patel
Analytics Engineer / Data Analyst
Leeds, UK

Experience
Senior Data Analyst, Moorland Insurance (2021 - present)
- Owns 60 dbt models on BigQuery that feed the finance and claims dashboards
- Writes advanced SQL daily; Python scripts to load CSV extracts into BigQuery
- Added dbt tests and Slack alerts for freshness and null checks
- Uses GitHub for version control; the dbt project runs on a scheduled job in dbt Cloud
- Reworked the claims star schema (facts and dimensions)

Data Analyst, Airedale Council (2019 - 2021)
- Excel and Power BI reporting, SQL Server queries

Education
BSc Mathematics, University of Sheffield

Skills: SQL, dbt, BigQuery, Python (pandas), Git, Looker Studio, Power BI

Other
Runs a monthly data-quality clinic for analysts at Moorland, volunteers teaching spreadsheets at a Leeds
charity, and holds a full UK driving licence.""",
        domain_fit=("adjacent", "same"),
        overall=(42, 72),
        checks=[
            Check("3+ years in data engineering", ("partial", "missing")),
            Check("strong sql and python", ("met",)),
            Check("bigquery", ("met",)),
            Check("airflow", ("missing", "partial")),
            Check("ci/cd", ("partial", "missing")),
            Check("dimensional modelling", ("met", "equivalent")),
            Check("spark", ("missing",)),
        ],
        split="fresh",
    ),
    Case(
        id="f-data-engineer-de",
        about="Data engineer with Spark/Airflow/Kafka against a Munich data engineering role",
        jd="""Senior Data Engineer (f/m/d) - Munich

Our mission
Autobahn Mobility connects 2 million drivers with charging points. Our data platform handles about 5 TB of events
a day, and the data engineering team is the backbone of pricing, routing and billing.

What you will do
- Design and run batch and streaming pipelines
- Own the quality and cost of our data lake on AWS
- Collaborate with data scientists on feature pipelines

What you bring
- A Bachelor's or Master's degree in computer science, engineering or related
- 5+ years of data engineering experience
- Production Apache Spark (PySpark) skills
- Orchestration with Apache Airflow
- Streaming with Kafka
- Strong SQL and experience with dbt
- Python and good engineering practice (tests, code review)
- Experience on AWS (S3, Glue, EMR)

Nice to have: Delta Lake or Iceberg, German language skills.

We offer relocation support, a Deutschlandticket, 30 vacation days and a flat hierarchy.""",
        resume="""Elena Petrova
Munich | elena.petrova@example.com

Senior Data Engineer, VoltGrid GmbH - Munich (2020 - present)
PySpark jobs on EMR processing 3 TB per day; Airflow DAGs for 120 pipelines; Kafka topics and Spark Structured
Streaming for charger telemetry; dbt models on Redshift; Delta Lake tables on S3 and Glue catalogue.
Introduced pytest-based data tests and mandatory code review.

Data Engineer, Datastream Solutions - Sofia (2016 - 2020)
Python ETL, SQL optimisation, first Airflow deployment.

Education
MSc Computer Science, Technical University of Sofia, 2016

Languages
English (fluent), German (B1), Bulgarian (native)

Skills: Python, SQL, Spark, Airflow, Kafka, dbt, AWS (S3, Glue, EMR, Redshift), Delta Lake

Other
Speaker at a Munich data meetup on cost control for data lakes, mentors two junior engineers and holds a
German residence permit that allows full-time work. Notice period of two months.""",
        domain_fit=("same",),
        overall=(72, 100),
        checks=[
            Check("bachelor's or master's degree", ("met",)),
            Check("5+ years of data engineering", ("met",)),
            Check("apache spark", ("met",)),
            Check("apache airflow", ("met",)),
            Check("streaming with kafka", ("met",)),
            Check("delta lake", ("met",)),
            Check("experience with dbt", ("met",)),
        ],
        split="fresh",
    ),
    Case(
        id="f-ml-scientist-vs-mle-uk",
        about="Data scientist (scikit-learn, notebooks) against an ML engineer role needing PyTorch and deployment",
        jd="""Machine Learning Engineer - Computer Vision (Cambridge, UK)

About Lumina Optics
We make inspection cameras for semiconductor plants. The ML group of 12 trains models that find defects at the
speed of the production line.

The role
You will train, optimise and deploy defect-detection models and own them in production on the factory floor.

Requirements
- MSc or PhD in machine learning, computer vision or a quantitative field
- 3+ years building and shipping ML models
- Strong PyTorch skills
- Experience with convolutional neural networks and object detection
- Model deployment and monitoring (MLflow, Docker, Kubernetes or similar)
- Good software engineering habits: Git, code review, unit tests
- Python and some C++

Nice to have: TensorRT or ONNX optimisation, publications.

Visa sponsorship is available for the right candidate. Generous pension, stock options and a bike scheme.""",
        resume="""Hannah Whitfield
Data Scientist

Experience
Data Scientist at Brookside Energy (Sept 2020 - present). Builds demand forecasting and customer segmentation
models in Python with scikit-learn and XGBoost, working mostly in Jupyter notebooks. Presents findings to
commercial teams. Handed over a gradient-boosting model to the engineering team who deployed it. Trained a small
PyTorch image classifier for a hackathon in 2022.

Graduate Analyst at Solent Bank (2018 - 2020). SQL reporting and Excel models.

Education
MSc Statistics, University of Edinburgh (2018)
BSc Mathematics, University of Bath (2017)

Skills
Python, scikit-learn, XGBoost, SQL, Git, some PyTorch, Tableau

Other
Volunteers as a data mentor for a charity helping school leavers learn statistics. Enjoys hill walking,
holds a full UK driving licence and has the right to work in the UK without sponsorship.""",
        domain_fit=("adjacent",),
        overall=(25, 55),
        checks=[
            Check("msc or phd", ("met", "partial", "equivalent")),
            Check("3+ years building and shipping", ("partial", "missing")),
            Check("strong pytorch", ("partial", "missing")),
            Check("object detection", ("missing",)),
            Check("mlflow", ("missing",)),
            Check("c++", ("missing", "partial")),
            Check("onnx", ("missing",)),
        ],
        split="fresh",
    ),
    Case(
        id="f-devops-negation-in",
        about="DevOps engineer with no hands-on Kubernetes and learning Terraform; AWS, Jenkins, Prometheus are real",
        jd="""DevOps Engineer - Chennai (on-site)

We are Velocity Pay, a payments gateway that processes 20 million transactions a month. Our platform runs on AWS
and we are moving from VMs to containers.

Key responsibilities
- Manage and improve CI/CD pipelines for 30 microservices
- Run and monitor production workloads
- Automate infrastructure provisioning
- Support developers during releases and incidents

Requirements
- 3 to 5 years of DevOps or SRE experience
- Strong hands-on experience with Kubernetes
- Infrastructure as code using Terraform
- Jenkins or GitLab CI pipelines
- AWS services: EC2, VPC, RDS, IAM
- Monitoring with Prometheus and Grafana
- Linux administration and Bash scripting
- AWS Certified DevOps Engineer or equivalent is a plus

Compensation is competitive. Medical insurance, PF, annual appraisal cycle.""",
        resume="""Suresh Kumar M
DevOps Engineer | Chennai

SUMMARY
DevOps engineer with 4 years of experience on AWS. I have no hands-on Kubernetes yet (only minikube labs) and am
learning Terraform; infrastructure so far was created through the console and CloudFormation.

EXPERIENCE
DevOps Engineer, Finserve Technologies (2021 - present)
- Maintain Jenkins pipelines for 18 services, build and deploy using Docker on EC2
- Manage VPCs, RDS and IAM policies on AWS
- Set up Prometheus and Grafana dashboards and alerting for production
- Bash scripts for log rotation and backups on Linux servers

CERTIFICATIONS
AWS Certified Solutions Associate (2022)

EDUCATION
B.E. Electronics and Communication, Anna University

OTHER
On call one week in four, handled the Diwali traffic peak last year without downtime, and runs a weekly
knowledge-share on incident reviews. Notice period 30 days.""",
        domain_fit=("same",),
        overall=(40, 70),
        checks=[
            Check("3 to 5 years of devops", ("met",)),
            Check("hands-on experience with kubernetes", ("missing", "partial")),
            Check("terraform", ("missing", "partial")),
            Check("jenkins or gitlab", ("met",)),
            Check("ec2, vpc, rds, iam", ("met",)),
            Check("prometheus and grafana", ("met",)),
            Check("aws certified devops", ("partial", "equivalent", "missing")),
        ],
        split="fresh",
    ),
    Case(
        id="f-sre-us",
        about="Experienced SRE against a senior SRE role; certification and on-call both present",
        jd="""Senior Site Reliability Engineer - Remote (US)

Company: Sundial Health. We run a telehealth platform used by 3 million members, and we take uptime seriously.

What you'll do
Keep our platform reliable, cost-aware and quick to change. You will define service level objectives with product
teams, improve observability and automate away toil.

What you'll need
- 5+ years in SRE, platform or production engineering
- Define and operate SLOs and error budgets
- Run Kubernetes clusters in production (EKS preferred)
- Terraform for infrastructure as code
- Proficiency in Go or Python for tooling
- Participate in an on-call rotation and lead incident response
- Observability with Datadog or a comparable stack
- AWS certification is a plus

We are a remote company. Competitive salary, 401k match, wellness stipend, and a $1,000 home office allowance.""",
        resume="""Marcus Bell
Site Reliability Engineer
marcus.bell@example.com | Denver, CO

Experience
Senior SRE, Cobalt Cloud (2019 - Present)
Introduced SLOs and error budgets for 22 services. Operate six EKS clusters with Terraform modules. Wrote
internal tooling in Go (deploy gate, cost reporter). Primary on-call and incident commander for major incidents,
cutting mean time to recovery from 55 to 21 minutes. Datadog dashboards and monitors.

SRE, Pinegrove Systems (2016 - 2019)
Managed Linux fleets, introduced Prometheus, wrote Python automation.

Systems Administrator, State of Colorado (2013 - 2016)

Certifications: AWS Certified Solutions Architect - Professional (2022)
Education: BS Information Systems, Colorado State University

Talks: spoke at a Denver reliability meetup on error budget policy (2023). Volunteer coach for a high
school robotics team. Authorised to work in the US.""",
        domain_fit=("same",),
        overall=(72, 100),
        checks=[
            Check("5+ years in sre", ("met",)),
            Check("slos and error budgets", ("met",)),
            Check("run kubernetes clusters", ("met",)),
            Check("terraform", ("met",)),
            Check("go or python", ("met",)),
            Check("on-call rotation", ("met",)),
            Check("aws certification", ("met",)),
        ],
        split="fresh",
    ),
    Case(
        id="f-qa-manual-vs-sdet-in",
        about="Manual QA with some Selenium against an SDET role; pipeline and coding depth are gaps",
        jd="""SDET / QA Automation Engineer - Pune

Orbitrek Systems builds fleet-management software. You will own the automated quality of two product squads
(web and API) and help developers shift testing left.

Responsibilities
- Design, write and maintain automated UI and API tests
- Integrate tests into the CI/CD pipeline and keep the suite fast and stable
- Triage failures, raise defects with clear reproduction steps
- Contribute to test strategy, performance and regression plans

Requirements
- 3+ years in QA with at least 2 years in test automation
- Hands-on with Selenium or Playwright
- Programming in Java or Python for test frameworks
- API testing with RestAssured or Postman
- Running tests in CI such as Jenkins or GitHub Actions
- Good understanding of Agile and defect lifecycle
- ISTQB certification is an advantage

Culture: informal, ownership-driven, no micromanagement. Hybrid, health insurance, annual bonus.""",
        resume="""Neha Joshi
QA Engineer | Pune
neha.joshi@example.com

Four years in software testing for web and API products.

Experience
QA Engineer - Kestrel Software (Aug 2021 - present)
 Writes and executes manual test cases for web releases; maintains a regression suite of 600 cases in TestRail
 Tests REST APIs in Postman collections with environment variables and assertions
 Built 25 Selenium WebDriver scripts in Java for smoke checks (run on my machine before releases)
 Raises and tracks defects in Jira; runs sprint demos

Junior Tester - Alto Systems (Jul 2020 - Jul 2021)
 Manual testing of an Android app

Education
B.Sc. Computer Science, Savitribai Phule Pune University
ISTQB Foundation Level (2021)

Other
Organises the monthly testing guild at Kestrel, mentors two new testers and is learning Playwright
through a weekend course. Open to a hybrid role in Pune.""",
        domain_fit=("same",),
        overall=(40, 70),
        checks=[
            Check("3+ years in qa", ("met",)),
            Check("selenium or playwright", ("met", "partial")),
            Check("java or python", ("met", "partial")),
            Check("restassured or postman", ("met", "equivalent")),
            Check("running tests in ci", ("missing", "partial")),
            Check("istqb", ("met",)),
        ],
        split="fresh",
    ),
    Case(
        id="f-android-ae",
        about="Android developer with Kotlin and Compose against a Dubai Android role",
        jd="""Senior Android Developer - Dubai

About Falcon Pay
Falcon Pay is a UAE-licensed digital wallet with 1.5 million users. Our Android app has a 4.7 rating and we want
to keep it that way.

Responsibilities
- Build and own new features in our Android app
- Migrate screens from XML layouts to Jetpack Compose
- Improve app performance, startup time and crash-free rate
- Mentor junior developers and review pull requests

Requirements
- 4+ years of native Android development
- Kotlin, coroutines and Flow
- Jetpack Compose and MVVM architecture
- Retrofit and OkHttp for networking
- Unit and UI testing (JUnit, Espresso)
- Publishing apps on Google Play
- Conversational Arabic is a bonus

Package: tax-free salary, annual flight allowance, medical insurance, end-of-service gratuity.""",
        resume="""Imran Sheikh
Android Developer
Dubai, UAE

Summary
Android developer with 6 years of experience building consumer finance apps. English, Hindi and conversational Arabic.

Experience
Android Developer, Emirates Pay (2020 - present)
- Lead engineer for the card management module; Kotlin, coroutines and Flow with MVVM
- Moved 14 screens from XML to Jetpack Compose
- Retrofit and OkHttp with certificate pinning
- Raised crash-free sessions from 98.6% to 99.7%
- Espresso and JUnit tests; published 40+ releases on Google Play
- Code reviews and onboarding of two juniors

Android Developer, Appforge (2017 - 2020)
- Java and Kotlin apps for retail clients

Education: B.Tech, Computer Science, Aligarh Muslim University

Other
Regular speaker at the Dubai Android meetup, valid UAE residence visa and driving licence, available on
one month's notice, and a contributor to two open-source Kotlin libraries.""",
        domain_fit=("same",),
        overall=(72, 100),
        checks=[
            Check("4+ years of native android", ("met",)),
            Check("coroutines and flow", ("met",)),
            Check("jetpack compose and mvvm", ("met",)),
            Check("retrofit and okhttp", ("met",)),
            Check("espresso", ("met",)),
            Check("google play", ("met",)),
            Check("arabic", ("met", "partial")),
        ],
        split="fresh",
    ),
    Case(
        id="f-ios-vs-flutter-in",
        about="iOS developer against a Flutter role; Swift/UIKit is adjacent, Dart and Flutter are missing",
        jd="""Flutter Developer - Mumbai (hybrid)

Wealthwise is a mutual-fund investing app with 800k downloads. We are rebuilding the app in Flutter to share one
codebase across iOS and Android.

You will
- Develop screens and flows in Flutter and Dart
- Implement state management using Bloc or Riverpod
- Integrate REST APIs and push notifications with Firebase
- Work with designers to keep the UI pixel perfect
- Release to the App Store and Google Play

Requirements
- 2+ years of mobile app development
- Proficiency in Flutter and Dart
- Experience with state management (Bloc, Riverpod, Provider)
- Firebase (Auth, Cloud Messaging, Analytics)
- Familiarity with RESTful APIs and JSON
- Understanding of app store release process

Good to have: native iOS or Android experience, unit and widget tests.

We offer ESOPs, a work-from-home allowance and a learning budget.""",
        resume="""Aditi Kulkarni
iOS Developer

EXPERIENCE
iOS Developer - Marigold Apps, Mumbai (Jun 2021 - present)
Builds the iPhone app for a grocery delivery start-up in Swift and UIKit, with some SwiftUI screens. Uses Firebase
for authentication, push notifications (FCM) and analytics. Integrates REST APIs with URLSession and Codable.
Responsible for App Store submissions and TestFlight builds. Wrote XCTest unit tests for view models.

Junior iOS Developer - Pixel Mango (2020 - 2021)
Objective-C maintenance and bug fixing.

SIDE WORK
Completed an online Flutter course and a to-do app (not published).

EDUCATION
B.E. Information Technology, University of Mumbai, 2020

OTHER
Presented a lightning talk on accessibility in iOS apps at a Mumbai meetup. Mentors two interns,
available on 30 days' notice and open to hybrid working in Mumbai.""",
        domain_fit=("adjacent", "same"),
        overall=(35, 65),
        checks=[
            Check("2+ years of mobile app", ("met",)),
            Check("proficiency in flutter and dart", ("missing", "partial")),
            Check("experience with state management", ("missing", "partial")),
            Check("firebase (auth", ("met",)),
            Check("restful apis", ("met",)),
            Check("app store release", ("met",)),
            Check("native ios or android", ("met",)),
        ],
        split="fresh",
    ),
    Case(
        id="f-appsec-vs-sysadmin-sg",
        about="IT helpdesk/sysadmin with Security+ against an application security engineer role",
        jd="""Application Security Engineer - Singapore

Aurum Bank Digital is the digital arm of a regional bank. The AppSec team of six reviews every new customer-facing
release and runs the bug bounty programme.

Responsibilities
- Perform threat modelling and secure design reviews with engineering teams
- Run SAST, DAST and dependency scanning, and triage results
- Penetration test web and mobile applications
- Coach developers on secure coding

Requirements
- 4+ years in application security or penetration testing
- Strong knowledge of the OWASP Top 10
- Hands-on with Burp Suite and similar tools
- Ability to read code in Java, Python or JavaScript
- Security certification such as OSCP, CISSP or equivalent
- Good written communication for reports

Benefits: bonus up to 3 months, flexible leave, training budget, medical and dental.""",
        resume="""Lee Chun Hao
IT Support Engineer | Singapore

Profile
Reliable IT support and systems administrator with 5 years in corporate IT and a growing interest in security.

Experience
Systems Administrator, Harbourline Logistics (2021 - present)
- Administer Windows Server and Active Directory for 400 users
- Manage firewall rules and VPN access, patch management with WSUS
- Respond to phishing reports and run quarterly staff awareness sessions
- Write PowerShell scripts for account provisioning

IT Support Technician, Sunrise Education (2019 - 2021)
- Helpdesk, hardware and printer support

Certifications
CompTIA Security+ (2023); CompTIA Network+ (2020)

Education
Diploma in Information Technology, Singapore Polytechnic

Other
Singapore Citizen who completed National Service as a signals technician. Does capture-the-flag
challenges on weekends to build security skills and volunteers as an IT helper for a charity.""",
        domain_fit=("adjacent",),
        overall=(5, 35),
        checks=[
            Check("4+ years in application security", ("missing",)),
            Check("owasp top 10", ("missing",)),
            Check("burp suite", ("missing",)),
            Check("java, python or javascript", ("missing",)),
            Check("security certification", ("partial", "missing")),
            Check("threat modelling", ("missing",)),
        ],
        split="fresh",
    ),
    Case(
        id="f-web-vs-embedded-de",
        about="Web full-stack developer against an embedded firmware role; cross-field",
        jd="""Embedded Software Engineer (m/w/d) - Stuttgart

About us
Neckar Drives develops motor controllers for electric bikes and light vehicles. Our firmware runs on small
microcontrollers and must be safe, small and predictable.

Your tasks
- Develop firmware in C for ARM Cortex-M microcontrollers
- Implement communication over CAN bus and UART
- Debug on target hardware using JTAG, oscilloscopes and logic analysers
- Write unit tests and take part in code reviews

Your profile
- Degree in electrical engineering, mechatronics or computer engineering
- 2+ years of embedded C development
- Experience with an RTOS such as FreeRTOS or Zephyr
- Knowledge of CAN bus
- Good German (B2) and fluent English
- Familiarity with functional safety (ISO 26262) is an advantage

We offer flexible working hours, company bike leasing, a canteen and 30 days of holiday.""",
        resume="""Tomasz Kowalski
Full-Stack Developer | Stuttgart

Experience
Full-Stack Developer, Webwerk GmbH (2021 - present)
React and Node.js applications for small businesses, PostgreSQL databases, deployment with Docker and GitHub Actions.
Built a Raspberry Pi dashboard in Python that reads temperature sensors for a client greenhouse.

Junior Web Developer, Pixelhof (2019 - 2021)
PHP and WordPress sites.

Education
B.Sc. Business Informatics, Hochschule Stuttgart, 2019

Languages
German (native), English (fluent), Polish (native)

Skills
JavaScript, TypeScript, React, Node.js, PostgreSQL, Python, Docker, basic Arduino

Other
Hobbies include building small electronics projects, volunteering at a Stuttgart maker space and cycling.
Holds a driving licence class B and is available on three months' notice with the right to work in
Germany.

Projects: built a small weather station with an Arduino and a few sensors, and a home automation script
that switches lights on a schedule.""",
        domain_fit=("different",),
        overall=(0, 30),
        checks=[
            Check("embedded c", ("missing",)),
            Check("rtos", ("missing",)),
            Check("knowledge of can bus", ("missing",)),
            Check("degree in electrical engineering", ("partial", "missing")),
            Check("good german", ("met",)),
            Check("jtag", ("missing",)),
        ],
        split="fresh",
    ),
    Case(
        id="f-support-eng-us",
        about="Tier-2 support engineer against a technical support role",
        jd="""Technical Support Engineer (Tier 2) - Remote, US

About Plexus
Plexus provides an API platform for appointment reminders to 6,000 customers. Our support team is the voice of the
product and works closely with engineering.

What you will do
- Investigate customer issues escalated from Tier 1, reproduce and diagnose them
- Read API logs, debug webhooks and inspect payloads
- Write SQL queries against read-only replicas to verify data
- Document solutions in our knowledge base and improve macros
- File clear bug reports for engineering and follow up

What we are looking for
- 2+ years in technical support, support engineering or similar
- Comfortable troubleshooting REST APIs with tools like Postman or curl
- Working SQL
- Experience with Zendesk or a similar ticketing system
- Excellent written English and a calm, helpful manner with customers
- Basic scripting in Python or Bash is a plus

We are a remote company. $75k - $90k, health, dental, 401k, and a team that is kind and funny.""",
        resume="""Chloe Martin
Technical Support Engineer | Raleigh, NC

Summary
Support engineer with 3 years of experience helping developers integrate with APIs.

Experience
Support Engineer II, Rivulet API (2022 - Present)
- Handle Tier 2 escalations: reproduce issues with Postman and curl, read logs in Datadog
- Debug webhook delivery failures and 4xx/5xx responses with customers
- Write SQL against a Postgres replica to confirm account data
- Maintain 120 Help Center articles and Zendesk macros; CSAT 96%
- Open well-formed engineering tickets in Jira with logs and repro steps

Customer Support Specialist, Brightbox (2021 - 2022)
- Email and chat support for a SaaS scheduling tool

Skills: Zendesk, Postman, curl, SQL, Bash, Python basics, Jira
Education: BA English, NC State University""",
        domain_fit=("same",),
        overall=(70, 100),
        checks=[
            Check("2+ years in technical support", ("met",)),
            Check("postman or curl", ("met",)),
            Check("working sql", ("met",)),
            Check("zendesk", ("met",)),
            Check("excellent written english", ("met",)),
            Check("python or bash", ("met",)),
        ],
        split="fresh",
    ),
    Case(
        id="f-ui-designer-vs-product-uk",
        about="UI designer with Figma and a design system against a product designer role needing research",
        jd="""Product Designer - Bristol / remote

We are Halcyon Energy, a green-tariff supplier with a small design team. The role is a mix of interaction design,
user research and system thinking for our customer app.

Responsibilities
- Lead design from discovery to delivery for features in our app
- Run user interviews and usability tests and share what you learn
- Contribute to and extend our design system in Figma
- Prototype flows and test them with customers
- Work to accessibility standards (WCAG 2.2)

Requirements
- 4+ years of product or UX design experience
- Strong Figma skills and prototyping
- Evidence of running user research
- Experience working in a design system
- Understanding of accessibility
- Portfolio showing end-to-end problem solving
- Ability to work with engineers in agile teams

Nice to have: motion design, front-end basics.

Salary 52-62k, 30 days holiday, 4-day week trials, carbon-neutral pension.""",
        resume="""Isla McKenzie
UI / Visual Designer

Bristol, UK | portfolio: islamckenzie.example.com

Experience
UI Designer - Marlow Digital Agency (2021 - present). Designs web and mobile interfaces for eight clients
including a retail bank. Builds and maintains a shared component library in Figma with variables and variants.
Creates clickable prototypes for stakeholder reviews. Ran a customer survey and two informal usability sessions
for one project. Works with front-end developers and hands off specs in Dev Mode.

Junior Designer - Studio Twelve (2020 - 2021). Social media graphics and brand guidelines.

Education: BA Graphic Design, University of the West of England, 2020

Skills: Figma, Adobe CC, prototyping, design systems, basic HTML and CSS, Lottie animations

Other: volunteers designing posters for a Bristol community arts centre; mentors two students at
university portfolio reviews.""",
        domain_fit=("same", "adjacent"),
        overall=(40, 70),
        checks=[
            Check("4+ years of product or ux", ("partial", "missing")),
            Check("figma skills", ("met",)),
            Check("evidence of running user research", ("partial", "missing")),
            Check("experience working in a design system", ("met",)),
            Check("understanding of accessibility", ("missing", "partial")),
            Check("portfolio", ("met",)),
            Check("front-end basics", ("met", "partial")),
        ],
        split="fresh",
    ),
    Case(
        id="f-backend-vs-pm-us",
        about="Backend engineer against a product manager role; SQL transfers, ownership of roadmap does not",
        jd="""Product Manager, Payments - New York or remote

Ledgerloop is a B2B payments platform. As the PM for payments you will own the roadmap for how businesses
collect and reconcile money from their customers.

About the role
You will talk to customers every week, write clear PRDs, and work with a squad of engineers and a designer to ship.
You are measured on adoption, revenue and customer satisfaction, not output.

Requirements
- 3+ years of product management experience in a software company
- Track record of owning a roadmap and prioritising trade-offs
- Ability to write product requirement documents
- Comfortable using SQL and analytics tools to answer questions
- Experience with payments, fintech or B2B SaaS
- Excellent stakeholder communication
- MBA or equivalent experience is a plus

We offer equity, comprehensive health benefits, 401k and a $2,000 learning stipend.""",
        resume="""Owen Park
Software Engineer | Brooklyn, NY

Summary
Backend engineer with 6 years of experience in fintech.

Experience
Senior Software Engineer - Paystream (2020 - Present)
 Builds Java and Kotlin services for card settlement and refunds
 Writes SQL to investigate reconciliation breaks and to size data fixes for finance
 Joined customer calls with the PM when integrations failed; wrote the technical sections of two design documents
 Mentors three engineers

Software Engineer - DataKettle (2017 - 2020)
 Python services for ad reporting

Education
BS Computer Science, Rutgers University, 2017

Skills: Java, Kotlin, Python, SQL, Postgres, Kafka, AWS

Other
Organises the weekly lunch-and-learn for the Paystream engineering team, volunteers teaching Python to
high school students on weekends and is open to relocating to New York or working remotely.""",
        domain_fit=("adjacent",),
        overall=(10, 40),
        checks=[
            Check("3+ years of product management", ("missing",)),
            Check("owning a roadmap", ("missing", "partial")),
            Check("product requirement documents", ("partial", "missing")),
            Check("sql and analytics", ("met", "partial")),
            Check("payments, fintech", ("met", "partial")),
            Check("mba", ("missing",)),
        ],
        split="fresh",
    ),
    Case(
        id="f-fresher-node-vs-django-in",
        about="Fresher with Node.js internships against a Django associate role; Python basics only",
        jd="""Associate Software Engineer - Python (Django)
Location: Noida | Experience: 0 - 1 year (freshers welcome)

Who we are
Softbridge Solutions is a 200-person product company in the HR-tech space. New joiners get a six-week bootcamp and a
buddy.

What you will work on
You will build features for our payroll product under the guidance of senior engineers, fix bugs and write tests.

Requirements
- B.E./B.Tech/MCA in Computer Science, IT or a related field (2024 or 2025 pass-outs)
- Good understanding of Python and object-oriented programming
- Knowledge of the Django framework
- Basic SQL and relational database concepts
- Understanding of REST API concepts
- Knowledge of Git
- Good problem-solving skills and understanding of data structures

Good to have: internship experience, Docker basics.

Selection: coding test, technical interview, HR round. Bond-free, health insurance and a joining bonus.""",
        resume="""Vikas Choudhary
B.Tech (CSE), 2025 | Noida | vikas.choudhary@example.com

INTERNSHIPS
Backend Intern - Zipcart, Gurugram (Jan - Jun 2025)
Built REST endpoints with Node.js and Express backed by MongoDB; fixed 30 bugs; wrote Jest tests; used Git and
GitHub pull requests daily.
Web Development Intern - CodeNest (Jun - Aug 2024)
Built React components for a student portal.

PROJECTS
- Expense tracker API (Node.js, Express, PostgreSQL) with JWT authentication
- Python scripts for CSV cleaning and a Tic-Tac-Toe game using OOP (Python basics course)

SKILLS
JavaScript, Node.js, Express, MongoDB, SQL basics, Python (basic), Git, Docker (basic)

EDUCATION
B.Tech Computer Science, Galgotias University, 7.9 CGPA. Solved 250 problems on LeetCode.

ACHIEVEMENTS
Hackathon finalist at the college tech fest 2024, and core member of the coding club where he ran weekly
practice sessions. Available to join immediately.""",
        domain_fit=("same",),
        overall=(42, 72),
        checks=[
            Check("b.e./b.tech/mca", ("met",)),
            Check("python and object-oriented", ("met", "partial")),
            Check("django framework", ("missing", "partial")),
            Check("basic sql", ("met",)),
            Check("rest api concepts", ("met",)),
            Check("data structures", ("met",)),
            Check("docker basics", ("met", "equivalent", "partial")),
        ],
        split="fresh",
    ),
    Case(
        id="f-accountant-uk",
        about="Qualified accountant against a UK financial accountant role",
        jd="""Financial Accountant - Reading, UK (hybrid)

About the company
Thames Valley Components is a family-owned manufacturer with a turnover of GBP 60m and 220 employees. The finance
team of seven is friendly and we promote from within.

Main duties
- Prepare the monthly management accounts and the year-end pack for the auditors
- Month-end close, accruals, prepayments and journals
- Balance sheet reconciliations, including bank and intercompany
- Prepare and submit VAT returns
- Support the budget and quarterly forecast process

Requirements
- ACA, ACCA or CIMA qualified (or finalist)
- 3+ years of experience in a financial accounting role
- Working knowledge of UK GAAP (FRS 102)
- Experience with Xero or Sage and strong Excel skills
- Strong attention to detail and the ability to meet deadlines

Desirable: experience in manufacturing, Power BI.

Benefits: 26 days holiday, pension, free parking and a Friday finish at 3pm.""",
        resume="""Rebecca Holloway ACCA
Reading, Berkshire

PROFILE
Qualified accountant with 5 years of experience in manufacturing and distribution businesses.

EXPERIENCE
Financial Accountant, Kennet Packaging Ltd (2020 - present)
- Produce monthly management accounts and the year-end audit file; liaise with auditors
- Run month-end close including accruals, prepayments and journals in Sage 200
- Reconcile bank, payroll and intercompany balances
- Prepare quarterly VAT returns and manage MTD submissions
- Help prepare the annual budget and rolling forecast

Assistant Accountant, Pryor & Co (2018 - 2020)
- Purchase ledger, sales ledger and bank reconciliations

QUALIFICATIONS
ACCA (qualified 2022); AAT Level 4

SKILLS
Sage 200, Xero, advanced Excel (pivot tables, lookups), FRS 102

OTHER
Full UK driving licence, available on one month's notice, volunteer treasurer for a local community
football club and mentor to two AAT students at Kennet.""",
        domain_fit=("same",),
        overall=(72, 100),
        checks=[
            Check("aca, acca or cima", ("met",)),
            Check("3+ years of experience in a financial accounting", ("met",)),
            Check("uk gaap", ("met", "equivalent")),
            Check("xero or sage", ("met",)),
            Check("vat returns", ("met",)),
            Check("balance sheet reconciliations", ("met",)),
            Check("power bi", ("missing",)),
        ],
        split="fresh",
    ),
    Case(
        id="f-hr-generalist-ae",
        about="HR generalist with UAE labour law experience against a Dubai HR generalist role",
        jd="""HR Generalist - Dubai, UAE

Our client, a 400-person hospitality group with hotels across the UAE, is looking for an HR Generalist to support
the head office and hotel teams.

Key responsibilities
- Manage the employee lifecycle: onboarding, contracts, visas, transfers and exits
- Run monthly payroll inputs and WPS salary processing with Finance
- Handle employee relations cases and keep UAE Labour Law compliance
- Maintain the HRIS and prepare headcount and turnover reports
- Support recruitment for hotel roles

Required
- Bachelor's degree in HR, Business or related
- 3+ years of generalist HR experience in the UAE
- Knowledge of UAE Labour Law and WPS
- Hands-on with an HRIS (Oracle HCM, Zoho People or similar)
- Good Excel
- CIPD or SHRM certification preferred
- Arabic is an advantage

Package includes visa, medical insurance, annual flight ticket and staff meals.""",
        resume="""Fatima Al Hashimi
HR Generalist
Dubai, UAE

SUMMARY
HR professional with 4 years of experience in UAE hospitality. Fluent in Arabic and English.

WORK EXPERIENCE
HR Executive, Marina Bay Hotels, Dubai (2021 - present)
 Onboarding for 250 staff including contracts, visa and Emirates ID processing
 Prepares monthly payroll input and WPS salary files with the finance team
 Handles grievance and disciplinary cases in line with UAE Labour Law
 Maintains Zoho People and monthly headcount and attrition reports
 Supports recruitment for front-office and F&B roles

HR Assistant, Gulf Retail, Sharjah (2019 - 2021)
 Personnel files, leave and attendance

EDUCATION AND CERTIFICATION
BBA Human Resources, University of Sharjah, 2019
CIPD Level 5 Associate Diploma (2023)

OTHER
Valid UAE residence visa and driving licence, available on one month's notice, and a volunteer at a Dubai
career fair for local graduates.""",
        domain_fit=("same",),
        overall=(72, 100),
        checks=[
            Check("bachelor's degree in hr", ("met",)),
            Check("3+ years of generalist hr", ("met",)),
            Check("uae labour law and wps", ("met",)),
            Check("hands-on with an hris", ("met",)),
            Check("cipd or shrm", ("met",)),
            Check("arabic", ("met",)),
        ],
        split="fresh",
    ),
    Case(
        id="f-saas-sales-us",
        about="B2B SaaS account executive with quota attainment against an AE role",
        jd="""Account Executive, Mid-Market - Chicago or remote

About Cadence
Cadence makes workforce scheduling software for restaurants and retailers. We have 1,800 customers, 120 employees
and are growing about 60% a year.

The job
You will own the full sales cycle for mid-market prospects with 100-1,000 employees, from first meeting to signed
contract.

Responsibilities
- Run discovery calls and product demos
- Build pipeline with outbound prospecting alongside marketing leads
- Negotiate and close contracts, working with legal and finance
- Forecast accurately in Salesforce

Requirements
- 3+ years closing B2B SaaS deals
- Consistent quota attainment of 100% or more
- Experience selling to HR or operations leaders
- Hands-on with Salesforce and a sales engagement tool
- Strong written and verbal communication
- Bachelor's degree preferred

Compensation: $90k base, $180k OTE, equity, medical and dental, 401k.""",
        resume="""Tyler Brooks
Chicago, IL | tyler.brooks@example.com

Account Executive at Shiftly (2021 - present)
Closed $1.4M in new ARR in 2023 against a $1.0M quota (140%); President's Club two years running. Sells to HR
directors at companies of 200-2,000 employees. Runs discovery, demos and negotiations through to signature.
Prospects with Outreach sequences and LinkedIn; 40% of pipeline is self-sourced. Forecasts weekly in Salesforce.

Sales Development Representative at Shiftly (2020 - 2021)
Booked 25 qualified meetings a month; promoted in 11 months.

Business Development Associate, Great Lakes Staffing (2018 - 2020)

Education
BA Communications, Loyola University Chicago, 2018

Other
Volunteer coach for a youth basketball league. Comfortable travelling up to 20% for customer meetings and
authorised to work in the US without sponsorship. References available on request from former managers at
Shiftly.""",
        domain_fit=("same",),
        overall=(70, 100),
        checks=[
            Check("3+ years closing b2b saas", ("met",)),
            Check("quota attainment", ("met",)),
            Check("hr or operations leaders", ("met",)),
            Check("salesforce and a sales engagement tool", ("met",)),
            Check("outbound prospecting", ("met",)),
            Check("bachelor's degree", ("met",)),
        ],
        split="fresh",
    ),
    Case(
        id="f-staff-nurse-uk",
        about="Registered nurse against an NHS-style ward role",
        jd="""Registered Nurse - Acute Medical Ward (Band 5), Birmingham

Midlands Community Hospital Trust is looking for a compassionate Registered Nurse to join a 28-bed acute medical
ward. We are a friendly team with a strong preceptorship programme.

Duties
- Plan, deliver and evaluate individual patient care
- Administer medicines including IV therapy in line with policy
- Take observations and recognise the deteriorating patient using NEWS2
- Work with doctors, therapists and social care on safe discharge
- Mentor student nurses and healthcare assistants

Essential
- Current NMC registration
- 1+ years of post-registration experience on an acute ward
- IV therapy competency
- Basic life support (BLS) certificate
- Excellent communication with patients and families

Desirable: venepuncture and cannulation, wound care or tissue viability interest.

We offer NHS pension, 27 days holiday plus bank holidays, relocation support and a sign-on bonus for
early starters.""",
        resume="""Grace Mwangi RN
Registered Nurse | Birmingham

Registration: NMC PIN 19A1234E (valid until 2027)

Experience
Staff Nurse - Acute Medical Unit, Queen's Heartlands Hospital (Sept 2021 - present)
On a 30-bed ward I deliver care for patients with COPD, heart failure and diabetes. I give IV antibiotics and
fluids, use NEWS2 for escalation, and coordinate discharges with physiotherapy and social workers. I mentor
student nurses on placement and supervise two healthcare assistants each shift.

Student Nurse placements - cardiology, community, A&E (2018 - 2021)

Education and training
BSc Adult Nursing, University of Birmingham (2021)
Intermediate IV therapy competency (2022); Cannulation and venepuncture (2022)
Immediate Life Support (valid 2025)

Other
Full UK driving licence, available on one month's notice, and a volunteer first aider at a local
Birmingham community centre on weekends.""",
        domain_fit=("same",),
        overall=(72, 100),
        checks=[
            Check("nmc registration", ("met",)),
            Check("1+ years of post-registration", ("met",)),
            Check("iv therapy competency", ("met",)),
            Check("basic life support", ("met", "equivalent", "partial")),
            Check("news2", ("met",)),
            Check("venepuncture and cannulation", ("met",)),
            Check("excellent communication", ("met",)),
        ],
        split="fresh",
    ),
    Case(
        id="f-marketing-b2c-vs-b2b-sg",
        about="B2C social media marketer against a B2B growth marketing role",
        jd="""Growth Marketing Manager (B2B SaaS) - Singapore

Context
Fieldnote sells expense management software to SMEs across Southeast Asia. We are 60 people, Series A, with an
ambitious pipeline target for next year.

You will
- Own demand generation across paid search, LinkedIn and email
- Plan content and SEO to bring inbound leads
- Run campaigns in HubSpot, with proper lead scoring and nurture flows
- Report pipeline, CAC and marketing-sourced revenue to the leadership team
- Work with sales on account-based campaigns

Requirements
- 4+ years in digital marketing, 2+ in B2B
- Hands-on with Google Ads and LinkedIn Ads
- Experience with HubSpot or a similar marketing automation platform
- SEO and content marketing
- Strong analytical skills with GA4 and attribution
- Comfortable with budgets of USD 30k a month

Nice to have: experience in fintech, Mandarin.

Perks: flexible work, MacBook of your choice, annual team trip, mental wellness stipend.""",
        resume="""Jia Hui Ong
Digital Marketing Manager

EXPERIENCE
Digital Marketing Manager, Petal & Pine (online lifestyle brand), Singapore - 2020 to now
Plans paid social and search for a consumer brand with monthly ad spend of SGD 25,000. Runs Google Ads and
Instagram/TikTok campaigns and email in Mailchimp. Grew organic traffic 70% in a year by publishing weekly blog
posts and fixing on-page SEO. Reports weekly on conversion and revenue in GA4.

Marketing Executive, Bloom Studio - 2018 to 2020
Social media calendars, influencer outreach, event promotion.

EDUCATION
BSc Communication Studies, Nanyang Technological University

Languages: English, Mandarin (native)
Skills: Google Ads, Meta Ads, Mailchimp, GA4, Canva, SEO

Other
Singapore PR, available on one month's notice. Speaks at a monthly local digital marketing meetup and
volunteers running social media for an animal shelter.""",
        domain_fit=("same", "adjacent"),
        overall=(38, 68),
        checks=[
            Check("4+ years in digital marketing", ("met",)),
            Check("budgets of usd 30k", ("partial", "met")),
            Check("google ads and linkedin ads", ("partial",)),
            Check("hubspot or a similar marketing automation", ("equivalent", "partial")),
            Check("seo and content marketing", ("met",)),
            Check("ga4", ("met",)),
            Check("mandarin", ("met",)),
        ],
        split="fresh",
    ),
    Case(
        id="f-maths-teacher-in",
        about="Mathematics teacher with CBSE experience but B.Ed pending against a PGT role",
        jd="""PGT Mathematics Teacher - CBSE Senior Secondary (Gurugram)

Oakridge International School is hiring a Post Graduate Teacher in Mathematics for classes 11 and 12.

Role overview
You will plan and deliver lessons that prepare students for board examinations and competitive tests, track progress
and support students who need extra help.

Responsibilities
- Teach Mathematics to classes 11 and 12 following the CBSE curriculum
- Prepare question papers, assess answer sheets and maintain records
- Guide students for JEE foundation and Olympiad preparation
- Communicate with parents during PTMs
- Use smart-class tools and digital resources

Eligibility
- Master's degree in Mathematics (minimum 50%)
- B.Ed from a recognised university
- 3+ years of teaching experience at senior secondary level
- Good command of English
- Proficiency in MS Office and smart-board tools

Benefits: subsidised accommodation, ward fee concession and PF.""",
        resume="""Kavita Sharma
Mathematics Teacher | Gurugram

Teaching experience
TGT Mathematics, Delhi Public Academy, Gurugram (April 2022 - present)
Teach classes 8 to 10 under CBSE, with a 94% pass rate in 2024 board results. Prepare unit tests and question papers,
evaluate answer sheets, and meet parents in every PTM. Trained a team of 6 students for the Mathematics Olympiad.
Use smart-boards and Google Classroom daily.

Home tutor (2020 - 2022) - classes 9 to 12 mathematics, mainly JEE foundation batches.

Qualifications
M.Sc. Mathematics, Delhi University, 2020 (68%)
B.Ed - final-year student, results awaiting (2025)
CTET Paper II qualified

Computer skills: MS Office, Google Workspace

Other
Co-ordinator of the school's Mathematics club, runs weekend doubt-clearing sessions for senior students,
and is willing to relocate within the Delhi NCR region on a one month notice.""",
        domain_fit=("same",),
        overall=(38, 68),
        checks=[
            Check("master's degree in mathematics", ("met",)),
            Check("b.ed", ("missing", "partial")),
            Check("3+ years of teaching experience at senior secondary", ("missing", "partial")),
            Check("cbse curriculum", ("met",)),
            Check("olympiad", ("met",)),
            Check("smart-board", ("met",)),
        ],
        split="fresh",
    ),
    Case(
        id="f-warehouse-vs-freight-ae",
        about="Warehouse supervisor against a freight forwarding coordinator role",
        jd="""Freight Forwarding Coordinator - Jebel Ali, Dubai

Al Noor Global Freight handles sea and air shipments for retailers and manufacturers moving goods through the UAE.
We are small enough that you will see every shipment through.

Responsibilities
- Coordinate sea and air import and export shipments from booking to delivery
- Prepare bills of lading, packing lists, commercial invoices and customs declarations
- Liaise with shipping lines, airlines, trucking companies and customs brokers
- Track containers and keep customers updated
- Check carrier invoices against quotes

Requirements
- 2+ years in freight forwarding or shipping operations in the GCC
- Knowledge of Incoterms and customs clearance procedures in the UAE
- Experience with freight management software such as CargoWise
- Strong Excel
- Excellent communication in English; Arabic or Hindi is useful

We offer a 6-day week with Friday half day, visa, insurance and a transport allowance.""",
        resume="""Arvind Nair
Warehouse and Operations Supervisor
Sharjah, UAE

EXPERIENCE
Warehouse Supervisor, Crescent Distribution (2021 - present)
- Supervise 25 staff across receiving, storage and dispatch for a 12,000 sqm warehouse
- Schedule inbound and outbound trucks; coordinate with 3PL transporters and customs brokers on clearance paperwork
- Maintain stock accuracy at 99.2% using Oracle WMS; prepare delivery notes and packing lists
- Prepare daily dispatch and inventory reports in Excel with pivot tables

Logistics Assistant, Sharjah Freight Services (2019 - 2021)
- Container tracking and updating the customer on ETA by phone and email

EDUCATION
B.Com, Kerala University

Languages: English, Hindi, Malayalam, basic Arabic

Other
Valid UAE driving licence and residence visa, available on one month's notice, forklift supervisor
certificate, and a first aid certificate renewed in 2024.""",
        domain_fit=("adjacent", "same"),
        overall=(35, 65),
        checks=[
            Check("2+ years in freight forwarding", ("partial", "met")),
            Check("incoterms", ("missing", "partial")),
            Check("cargowise", ("equivalent", "partial", "missing")),
            Check("bills of lading", ("missing", "partial")),
            Check("strong excel", ("met",)),
            Check("arabic or hindi", ("met",)),
        ],
        split="fresh",
    ),
    Case(
        id="f-civil-vs-hotel-manager-ae",
        about="Site civil engineer against a restaurant manager role; cross-field",
        jd="""Restaurant Manager - Fine Dining, Abu Dhabi

Saffron Terrace is a 90-cover fine-dining restaurant inside a five-star hotel on the Corniche. We are looking for a
Restaurant Manager who loves hospitality and leads from the floor.

Responsibilities
- Lead a team of 28 across floor, bar and host stand, and run pre-shift briefings
- Deliver a consistently excellent guest experience and handle complaints with grace
- Manage rosters, labour cost and stock control to budget
- Ensure compliance with food safety and health regulations (HACCP)
- Drive revenue through upselling and private dining enquiries

Requirements
- 4+ years in restaurant management in a hotel or premium restaurant
- Strong knowledge of food and beverage service standards
- Experience with a point-of-sale system such as Micros or Toast
- HACCP or food hygiene certification
- Fluent English; Arabic or French is an advantage
- Flexible with evenings, weekends and public holidays

We offer accommodation, uniform, transport, medical insurance, and service charge share.""",
        resume="""Rahul Deshpande
Civil Engineer

PROFILE
Site engineer with 5 years of experience on residential tower projects in Dubai and Pune.

EXPERIENCE
Site Engineer, Pinnacle Contracting LLC, Dubai (2020 - present)
Supervises RCC works for a 32-storey tower: formwork, rebar inspection and concrete pours. Prepares daily progress
reports, subcontractor measurements and monthly billing. Coordinates a team of 40 foremen and labourers. Uses
AutoCAD and Primavera P6. Enforces site safety rules and conducts toolbox talks.

Junior Engineer, Shree Constructions, Pune (2018 - 2020)
Quantity take-off and site layout.

EDUCATION
B.E. Civil Engineering, Pune University, 2018

CERTIFICATES
NEBOSH IGC (2021)

Other
Valid UAE driving licence and residence visa. Available on one month's notice. Plays cricket for a Dubai
club on weekends and speaks English, Hindi and Marathi.""",
        domain_fit=("different",),
        overall=(0, 28),
        checks=[
            Check("4+ years in restaurant management", ("missing",)),
            Check("food and beverage service standards", ("missing",)),
            Check("point-of-sale", ("missing",)),
            Check("haccp or food hygiene", ("missing",)),
            Check("arabic or french", ("missing", "partial")),
            Check("lead a team of 28", ("partial", "missing")),
        ],
        split="fresh",
    ),
    Case(
        id="f-support-vs-counsel-uk",
        about="Customer service advisor against an in-house legal counsel role; cross-field",
        jd="""In-house Legal Counsel (Commercial) - London

Vantage Freight Tech is a scale-up with 300 staff and customers in 20 countries. Our two-person legal team needs a
commercially minded lawyer to join us.

What you will do
You will draft, negotiate and advise on a wide range of commercial agreements, and be the first call for sales
and procurement colleagues when contracts get tricky.

Responsibilities
- Draft and negotiate customer and supplier contracts, NDAs and DPAs
- Advise on GDPR and data protection questions
- Support the sales team with deal structures and redlines
- Maintain legal templates and the contract repository
- Help with company secretarial and compliance tasks

Requirements
- Qualified solicitor in England and Wales (or equivalent) with 3+ years PQE
- Experience in technology or SaaS commercial contracts
- Working knowledge of UK GDPR
- Commercial awareness and pragmatic risk judgement
- LLB or law conversion course

Package: bonus, share options, hybrid working, private medical and a legal training budget.""",
        resume="""Callum Reid
Customer Service Advisor | Manchester

Summary
Friendly advisor with 3 years in customer-facing roles, calm with upset customers and quick to learn systems.

Experience
Customer Service Advisor, Northern Power Co. (2022 - present)
 Handles 60 calls and emails a day about billing, meter readings and complaints
 Resolves cases under the company's complaints procedure; CSAT 93%
 Follows data protection rules when verifying callers and handling personal data
 Updates the internal knowledge base and trains new starters

Sales Assistant, Dunmore Homeware (2020 - 2022)
 Till operation, stock replenishment and customer queries

Education
A-levels (English Literature, History, Business Studies), 2020
Level 2 Certificate in Customer Service

Other
Volunteers weekends at a local food bank, enjoys debating and was captain of the college debating
society. Full UK driving licence and available with two weeks' notice.""",
        domain_fit=("different",),
        overall=(0, 25),
        checks=[
            Check("qualified solicitor", ("missing",)),
            Check("technology or saas commercial contracts", ("missing",)),
            Check("uk gdpr", ("missing", "partial")),
            Check("draft and negotiate", ("missing",)),
            Check("llb or law", ("missing",)),
            Check("commercial awareness", ("missing", "partial")),
        ],
        split="fresh",
    ),
    Case(
        id="f-hotel-vs-accountant-us",
        about="Hotel front-desk lead against an accounts payable accountant role",
        jd="""Accounts Payable Accountant - Columbus, OH

We are Midwest Fastener Supply, a distributor of industrial fasteners with 12 branches, and our back office is in
Columbus. Our AP team processes 4,000 invoices a month.

Duties
- Process vendor invoices with three-way match
- Prepare weekly check and ACH payment runs
- Reconcile vendor statements and resolve discrepancies
- Accrue unbilled expenses at month end
- Handle 1099 reporting at year end

Qualifications
- Associate's or Bachelor's degree in accounting or finance
- 2+ years of accounts payable experience
- Working knowledge of an ERP such as NetSuite or Microsoft Dynamics
- Excel skills including VLOOKUP and pivot tables
- Accuracy, integrity and the ability to meet payment deadlines
- CPA candidate a plus

Benefits include medical, dental, 401(k) match and a hybrid schedule after training.""",
        resume="""Danielle Foster
Front Desk Supervisor | Columbus, OH

Experience
Front Desk Supervisor, Riverside Suites Hotel (2021 - present)
Leads a team of 9 agents. Handles check-in and check-out, nightly cash reconciliation, credit card
settlement and daily deposit reports. Resolves guest billing disputes and posts charges in Opera PMS.
Trains new hires and builds the weekly rota.

Guest Services Agent, Lakeview Inn (2018 - 2021)

Education
Associate degree, Hospitality Management, Columbus State Community College

Skills
Opera PMS, Microsoft Excel (basic formulas), cash handling, conflict resolution, Spanish (conversational)

Other
Volunteer coordinator for a charity breakfast every month, comfortable working evenings and holidays, and
available with two weeks' notice. Recognised as employee of the quarter twice at Riverside Suites.

Certifications: CPR and first aid (2024); Food Handler card. Trains new hires on cash handling policy and
balances the register every shift without variance.""",
        domain_fit=("different",),
        overall=(0, 30),
        checks=[
            Check("2+ years of accounts payable", ("missing",)),
            Check("three-way match", ("missing",)),
            Check("netsuite or microsoft dynamics", ("missing",)),
            Check("vlookup and pivot tables", ("partial", "missing")),
            Check("accounting or finance", ("missing", "partial")),
            Check("1099", ("missing",)),
        ],
        split="fresh",
    ),
    Case(
        id="f-teacher-vs-sales-in",
        about="Primary school teacher against an inside sales role with a revenue target",
        jd="""Inside Sales Executive (EdTech) - Bengaluru

We are Learnloop, an online test-prep platform. You will call and chat with parents of Class 8-12
students, explain our
programs and convert enquiries into paid enrolments.

What you will do
- Handle 40+ inbound and outbound calls a day
- Understand student needs and recommend the right course
- Follow up with leads on WhatsApp and email through the CRM
- Achieve monthly revenue targets (typical target: Rs 6 lakh)
- Log all conversations in our CRM

What we need
- 1+ years of inside sales or telesales experience, preferably in edtech or B2C
- Proven record of meeting monthly sales targets
- Excellent spoken English and Hindi; Kannada is a plus
- Comfortable with CRM tools such as Salesforce or Zoho
- Graduate in any discipline

Compensation: Rs 4.5 - 6 LPA fixed plus uncapped incentives. Fast promotions, weekly offs on Sundays.""",
        resume="""Meera Iyer
Primary School Teacher | Bengaluru

EXPERIENCE
Class Teacher (Grades 3-5), Sunrise Public School, Bengaluru (June 2021 - present)
Plans daily lessons in English, Maths and EVS for 38 students, assesses progress and speaks to parents at
termly meetings. Organised a school fair that raised Rs 1.2 lakh for a library. Uses Google Classroom and
WhatsApp groups to keep parents informed.

Teaching Assistant, Bright Kids Montessori (2019 - 2021)

EDUCATION
B.A. English Literature, Bangalore University, 2019
B.Ed., 2021

LANGUAGES
English, Hindi, Kannada (native), Tamil

Other
Volunteers weekends teaching spoken English to children of domestic workers, enjoys singing in a choir,
and is available on one month's notice. Open to relocating within Bengaluru.

Achievements: Best Class Teacher award 2023; organised parent workshops on exam stress that 120 parents
attended; handles 40 parent calls on a typical result day.""",
        domain_fit=("different", "adjacent"),
        overall=(8, 38),
        checks=[
            Check("1+ years of inside sales", ("missing",)),
            Check("meeting monthly sales targets", ("missing", "partial")),
            Check("spoken english and hindi", ("met",)),
            Check("revenue targets", ("missing", "partial")),
            Check("crm tools", ("missing",)),
            Check("graduate in any discipline", ("met",)),
        ],
        split="fresh",
    ),
    Case(
        id="f-ops-manager-vs-analyst-de",
        about="Manufacturing operations manager against a marketing analytics role; cross-field",
        jd="""Marketing Analyst (m/w/d) - Hamburg

About us
Elbe Outdoor sells hiking gear online in 12 European markets. The marketing team of 14 wants an analyst
who can find the
story in the numbers and help us spend wisely.

Your tasks
- Build and maintain marketing dashboards in Looker Studio and Power BI
- Analyse campaign performance across paid search, social and email
- Run attribution and incrementality analysis
- Support A/B tests on the website and newsletters
- Present insights to the marketing leadership each month

Your profile
- Degree in marketing, economics, statistics or similar
- 2+ years of experience in marketing or web analytics
- Very good SQL skills
- Experience with GA4 and Google Ads reporting
- Fluent English and German skills (B2 or better)
- Curiosity and structured thinking

We offer remote days, 30 vacation days, a bike leasing programme and an annual hiking week.""",
        resume="""Markus Brandt
Operations Manager - Manufacturing

Experience
Operations Manager, Brandt Metallbau GmbH (2017 - present)
Responsible for a 60-person production plant making steel components. Reduced scrap from 6.2% to 3.8% with
lean methods and OEE tracking. Plans shifts, maintenance and purchasing, and manages a budget of EUR 8m.
Reports KPIs weekly to the managing director. Led the roll-out of a new ERP (SAP Business One).

Production Planner, Weser Maschinen AG (2013 - 2017)

Education
Dipl.-Ing. Wirtschaftsingenieurwesen (Industrial Engineering), Universitat Bremen, 2013

Skills
Lean manufacturing, Six Sigma Green Belt, Excel (advanced), SAP Business One, basic SQL queries
Languages: German (native), English (fluent)

Other
Hobbies: hiking, cycling and volunteering as a coach for a youth handball team. Driving licence class B,
available on three months' notice, and holds a valid German work contract history.""",
        domain_fit=("different",),
        overall=(0, 28),
        checks=[
            Check("2+ years of experience in marketing", ("missing",)),
            Check("looker studio and power bi", ("missing",)),
            Check("attribution", ("missing",)),
            Check("very good sql", ("partial", "missing")),
            Check("ga4", ("missing",)),
            Check("german skills", ("met",)),
        ],
        split="fresh",
    ),
    Case(
        id="f-legal-vs-hrbp-in",
        about="Corporate legal associate against an HR business partner role; adjacent employment-law overlap only",
        jd="""HR Business Partner - Gurugram

About the role
We are a 1,500-person BPO looking for an HR Business Partner to support operations heads for three delivery centres.
You will be the trusted advisor on people matters and help managers build great teams.

Responsibilities
- Partner with business leaders on workforce planning, org design and talent reviews
- Drive performance management cycles and succession planning
- Handle employee relations cases and investigations
- Use HR analytics to spot attrition risk and recommend actions
- Ensure compliance with labour laws and company policies

Requirements
- MBA or PGDM in HR from a reputed institute
- 6+ years in HR, with at least 2 years as an HRBP
- Experience in the BPO/IT-ES industry with large employee populations
- Strong knowledge of Indian labour laws
- Excellent stakeholder management and coaching skills
- Working knowledge of HRMS (Darwinbox, SAP SuccessFactors)

Compensation as per industry standards. Cab facility and medical cover provided.""",
        resume="""Shruti Banerjee
Associate, Corporate & Employment Law | New Delhi

Experience
Associate, Khanna & Rao Associates (2019 - present)
Advises corporate clients on employment contracts, POSH compliance, standing orders and termination
processes. Drafted employee handbooks for four companies and handled labour court proceedings under the Industrial
Disputes Act. Conducted three internal inquiry investigations for a large IT-services client. Regularly
presents policy training to HR teams.

Legal Intern, various firms (2018 - 2019)

Education
LL.B. (Hons), National Law University Delhi, 2019
Certificate in Labour Law and HR practice (2022)

Other
Member of the Delhi High Court Bar Association, speaks English, Hindi and Bengali, and volunteers at a
legal aid clinic every second Saturday. Available on two months' notice.

Publications: co-authored a short article on the POSH Act for a bar journal; speaks at HR forums on
termination procedures and wage code changes.""",
        domain_fit=("adjacent",),
        overall=(10, 40),
        checks=[
            Check("mba or pgdm", ("missing",)),
            Check("6+ years in hr", ("missing",)),
            Check("bpo/it-es", ("partial", "missing")),
            Check("indian labour laws", ("met", "partial")),
            Check("employee relations cases and investigations", ("partial", "met", "equivalent")),
            Check("hrms", ("missing",)),
        ],
        split="fresh",
    ),
    Case(
        id="f-banker-vs-site-engineer-uk",
        about="Retail banking relationship manager against a site engineer role; cross-field",
        jd="""Graduate Site Engineer - Civil (Leeds / Yorkshire)

Calder & Stone Construction delivers roads, drainage and small bridge schemes for local authorities. We are
looking for a Site Engineer to join our graduate programme and work towards chartership.

Responsibilities
- Set out and check levels on site using total stations and GPS
- Supervise subcontractors and check quality of work
- Complete daily diaries, measure work done and prepare monthly valuations
- Take part in toolbox talks and risk assessments
- Support the project manager with programme updates

Requirements
- Degree in Civil Engineering accredited by ICE or equivalent
- Valid CSCS card (or willingness to obtain one)
- Working knowledge of AutoCAD
- Understanding of health and safety on construction sites
- Full UK driving licence
- Willingness to work on site in all weathers and travel across Yorkshire

Desirable: SMSTS certificate, previous site experience.

Benefits: company vehicle, chartership support, pension and a 35-hour week for summer working.""",
        resume="""Naveen Rao
Retail Banking Relationship Manager

EXPERIENCE
Relationship Manager - Premier Banking, Pennine Building Society (2018 - present)
Manages a portfolio of 220 customers, advising on mortgages, savings and insurance. Exceeded sales targets for
four consecutive years. Completes regulatory suitability reports and anti-money laundering checks.
Mentors two new advisers.

Customer Adviser, Halifax branch (2016 - 2018)

EDUCATION
BA Economics, University of York, 2016
Certificate in Mortgage Advice and Practice (CeMAP)

Full UK driving licence. Skills: financial planning, CRM, Excel, customer negotiation

Other
Volunteer treasurer for a local running club and a keen hillwalker who does not mind working outdoors in
all weathers. Available on one month's notice and willing to travel across Yorkshire for work.

Projects: helped organise the branch refurbishment during 2022, managing the contractor schedule and
customer communications during the works.""",
        domain_fit=("different",),
        overall=(0, 25),
        checks=[
            Check("degree in civil engineering", ("missing",)),
            Check("cscs", ("missing",)),
            Check("autocad", ("missing",)),
            Check("health and safety", ("missing",)),
            Check("driving licence", ("met",)),
            Check("total stations", ("missing",)),
        ],
        split="fresh",
    ),
    Case(
        id="f-sales-fresher-vs-logistics-sg",
        about="Sales graduate with an internship against a logistics planner role; cross-field",
        jd="""Logistics Planner (Supply Chain) - Singapore

Join Straits Cargo Link, a regional 3PL with warehouses in Singapore and Johor. As a Logistics Planner you will plan
and optimise daily transport and warehouse movements for a portfolio of retail customers.

Responsibilities
- Plan inbound and outbound shipments and schedule trucks and drivers
- Monitor delivery KPIs such as on-time-in-full and cost per drop
- Resolve exceptions with carriers, warehouse teams and customers
- Update the transport management system (TMS) and prepare weekly reports
- Identify route consolidation opportunities to reduce cost

Requirements
- 2+ years of logistics, supply chain or transport planning experience
- Degree in supply chain, logistics, business or engineering
- Working knowledge of a TMS or WMS
- Advanced Excel (pivot tables, formulas)
- Good problem-solving skills under time pressure
- Singapore Citizen or PR preferred

Perks: 5-day week, annual wage supplement, medical, dental and staff discounts.""",
        resume="""Tan Yi Xuan
Business Graduate | Singapore

EDUCATION
Bachelor of Business (Marketing), Nanyang Business School, 2025 (Second Upper Honours)

INTERNSHIPS
Sales Intern, BrightDeal Pte Ltd (Jun - Dec 2024)
Cold-called 40 SME prospects a day and booked 60 meetings over 6 months; kept the pipeline in HubSpot and wrote weekly
call summaries for the sales manager.
Marketing Intern, Orchid Cafe Group (May - Aug 2023)
Managed Instagram posts and measured weekly engagement in Excel.

LEADERSHIP
Events Director, NTU Business Club - organised a 300-person career fair on a S$15,000 budget.

SKILLS
Excel (pivot tables), PowerPoint, HubSpot, Canva, English and Mandarin
Singapore Citizen

OTHER
Volunteered 80 hours with a community food-distribution drive. Completed National Service. Available to
start immediately and willing to work on a rotating shift if required.""",
        domain_fit=("different",),
        overall=(5, 33),
        checks=[
            Check("2+ years of logistics", ("missing",)),
            Check("degree in supply chain", ("partial", "met", "equivalent")),
            Check("tms or wms", ("missing",)),
            Check("advanced excel", ("partial", "met")),
            Check("singapore citizen", ("met",)),
            Check("transport management system", ("missing",)),
        ],
        split="fresh",
    ),
    Case(
        id="f-nurse-vs-contact-centre-us",
        about="Hospital nurse against a customer service representative role; transferable communication only",
        jd="""Customer Service Representative - Remote (US)

Brightwave Energy is hiring remote Customer Service Representatives to support our residential solar
customers by phone,
chat and email. Full training is provided, but we need strong basics.

Your day
You will help customers with billing questions, system monitoring, scheduling service visits and resolving complaints.
You will work in Zendesk and our billing platform.

Requirements
- 1+ years in a customer service or call-centre role
- Typing speed of 45+ words per minute
- Experience using a CRM or ticketing tool such as Zendesk
- Comfort handling billing questions and payments
- Ability to work a rotating schedule including some weekends
- Reliable home internet and a quiet workspace
- Bilingual in English and Spanish is a plus

Compensation: $19 - $22/hour, health benefits after 30 days, paid training and a monthly internet stipend.""",
        resume="""Angela Rivera, RN
Registered Nurse | Tampa, FL

Experience
Staff Nurse, Med-Surg Unit, Bayside Medical Center (2019 - present)
Cares for 5 to 6 patients a shift; communicates with anxious patients and families; documents in Epic; coordinates
with pharmacy, labs and case managers; answers the unit phone and triages requests. Precepts new nurses.
Float pool nurse for three years; adapts quickly to new teams and systems.

Patient Care Technician, Gulf Coast Rehab (2016 - 2019)

Education & licences
BSN, University of South Florida, 2019; Florida RN licence; BLS and ACLS

Languages
English and Spanish (fluent)

Other
Reliable home internet, a dedicated quiet office room, and availability on weekends. Volunteers at a free
health clinic once a month and is looking for a role with a predictable remote schedule.""",
        domain_fit=("different", "adjacent"),
        overall=(10, 38),
        checks=[
            Check("1+ years in a customer service", ("missing", "partial")),
            Check("typing speed", ("missing",)),
            Check("crm or ticketing tool", ("missing", "partial")),
            Check("billing questions and payments", ("missing",)),
            Check("rotating schedule", ("met", "partial", "equivalent")),
            Check("english and spanish", ("met",)),
        ],
        split="fresh",
    ),
]
