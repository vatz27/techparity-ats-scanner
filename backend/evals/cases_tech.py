"""Labelled eval cases for technical roles (see evals/cases.py for the format and labelling rules).

Synthetic people and fictional companies only. Labels were written from a recruiter's point of view before the
engine was run on them; where two statuses are defensible both are listed. A check expecting "not extracted" marks
JD noise (benefits, EEO text, company blurb) that must not become a requirement.
"""

from evals.cases import Case, Check

# ---------------------------------------------------------------- backend

JAVA17_JD = """Senior Java Backend Engineer
About us
Ledgerline builds payment rails for small banks across Southeast Asia. We are a remote-first team of 80 people.

Requirements
- 5+ years of backend development
- Java 17 in production
- Spring Boot 3 and Spring Data JPA
- PostgreSQL schema design and query tuning
- Messaging with RabbitMQ or Kafka
- Docker and Kubernetes
Nice to have
- GraalVM native images

Benefits
- Private medical cover for you and your family
- Annual learning budget of USD 1,500"""

JAVA8_RESUME = """Tobias Wren
Backend Engineer | Pune

EXPERIENCE
Senior Software Engineer, Kestrel Logistics (Apr 2021 - Present)
- Maintain a Java 8 Spring MVC monolith that handles 400k shipments a month
- Wrote the plan to upgrade the monolith to Java 11; the upgrade has not started
- Tuned slow Postgres queries with EXPLAIN ANALYZE, cutting report time from 9 min to 50 s
- Published shipment events to RabbitMQ for the tracking service
- Packaged services as Docker images deployed to Kubernetes by the platform team

Software Engineer, Orbis Retail (Feb 2016 - Mar 2021)
- Built inventory APIs in Java 8 with Spring Boot 1.5 and Hibernate
- Designed the Postgres schema for stock reservations

SKILLS
Java 8, Spring Boot, Spring MVC, Hibernate, Postgres, RabbitMQ, Docker"""

PY3_JD = """Python Backend Developer
Requirements
- 3+ years of professional backend development in Python
- Python 3 with type hints
- Django or FastAPI
- asyncio and async web services
- MySQL or PostgreSQL
- Writing tests with pytest
Nice to have
- Celery task queues"""

PY2_PHP_RESUME = """Ines Valcourt
Senior PHP Developer

EXPERIENCE
Senior PHP Developer, Corvid Commerce (Sep 2017 - Present)
- Lead developer on a Laravel storefront doing 3,000 orders a day
- MySQL schema changes and query optimisation
- PHPUnit test suite grown from 0 to 1,400 tests

Developer, Tidewater Media (Jan 2013 - Aug 2017)
- Maintained Python 2.7 scraping scripts and a Django 1.4 content site
- Wrote cron jobs in Python 2.7 to publish articles

SKILLS
PHP, Laravel, MySQL, PHPUnit, Python 2.7, Django"""

GO_JD = """Backend Engineer (Go)
Requirements
- Production experience writing services in Go
- gRPC and Protocol Buffers
- PostgreSQL
- Observability with OpenTelemetry
Nice to have
- Writing Kubernetes operators"""

NODE_GO_SIDE_RESUME = """Daniel Okafor
Node.js Engineer

SUMMARY
Node.js engineer with 6 years of experience. No production experience with Go yet; I have written a small Go CLI as
a side project.

EXPERIENCE
Node.js Engineer, Brightpath Health (May 2020 - Present)
- Built appointment and billing services in Node.js and TypeScript
- Added gRPC with Protocol Buffers between the billing and claims services
- PostgreSQL schema design and migrations with Knex

PROJECTS
- logslice: a small Go CLI that filters JSON logs (side project, 300 lines)

SKILLS
Node.js, TypeScript, gRPC, PostgreSQL, Docker"""

DOTNET_JD = """.NET Developer
Requirements
- 4+ years of C# development
- ASP.NET Core Web APIs on .NET 6 or later
- Entity Framework Core
- SQL Server
- CI/CD with Jenkins
- Azure App Service
Nice to have
- Blazor"""

DOTNET_RESUME = """Kavya Raghunathan
Software Engineer

EXPERIENCE
Software Engineer, Harbourline Insurance (Jul 2020 - Present)
- Built ASP.NET Core 8 Web APIs for policy quotes, 1.2M calls a day
- EF Core code-first migrations across 6 databases
- SQL Server stored procedures and index tuning
- YAML pipelines in Azure DevOps that deploy to Azure App Service

Junior Developer, Pixelmint (Jan 2019 - Jun 2020)
- WinForms desktop tools in C# for the warehouse team

SKILLS
C#, ASP.NET Core, EF Core, SQL Server, Azure DevOps, Azure App Service"""

NODE_JD = """Backend Engineer, Node.js
Requirements
- Node.js and TypeScript
- Serverless on AWS Lambda with API Gateway
- Amazon DynamoDB data modelling
- Event messaging with Amazon SQS and SNS
- Infrastructure as code with AWS CDK or Terraform
Nice to have
- GraphQL"""

NODE_SERVERLESS_RESUME = """Leila Haddad
Backend Developer

EXPERIENCE
Backend Developer, Quillstone (Aug 2021 - Present)
- Built NodeJS/TS services deployed as Lambda functions behind API GW
- Single-table design on Dynamo for orders and invoices
- Fan-out of order events through SNS topics into SQS queues
- Deployed every stack with the Serverless Framework

Junior Developer, Quillstone (Jan 2020 - Jul 2021)
- Express.js admin APIs and Jest tests

SKILLS
NodeJS, TS, AWS (Lambda, Dynamo, SQS, SNS), Serverless Framework"""

PY5_JD = """Senior Python Engineer
Requirements
- 5+ years of Python experience
- Flask or FastAPI microservices
- Redis
- Docker
- Strong SQL skills
Nice to have
- Experience in fintech"""

PHP_TO_PY_RESUME = """Arjun Malhotra
Software Engineer

EXPERIENCE
Software Engineer, Marlow Fintech (Jan 2025 - Present)
- FastAPI microservices in Python for loan disbursal
- Redis caching for credit-score lookups
- Dockerised every service; wrote the compose setup for local runs

PHP Developer, Cobalt Web (Jun 2018 - Dec 2024)
- Laravel apps for 20 agency clients
- Hand-written MySQL queries for monthly reports

SKILLS
Python, FastAPI, PHP, Laravel, MySQL, Redis, Docker"""

RUST_JD = """Systems Engineer (Rust)
Requirements
- Production Rust, async with Tokio
- Systems programming in C or C++
- Linux networking and performance profiling
- Concurrency and lock-free data structures
Nice to have
- WebAssembly"""

CPP_RUST_LEARNER_RESUME = """Mikhail Sorensen
Senior C++ Engineer

EXPERIENCE
Senior C++ Engineer, Quillon Trading (Jan 2018 - Present)
- Low-latency order gateway in C++20, p99 under 8 microseconds
- Lock-free ring buffers between the market-data and strategy threads
- Profiled with perf and flame graphs on Linux; kernel-bypass networking with DPDK

C++ Developer, Arcwell Systems (Jul 2014 - Dec 2017)
- Network monitoring agent in C++11

Currently learning Rust (Rustlings, Advent of Code 2025); not used at work.

SKILLS
C++, C, Linux, DPDK, perf"""

# ---------------------------------------------------------------- frontend / full-stack

FE_JD = """Frontend Engineer
Requirements
- 3+ years building web apps with React
- TypeScript
- Next.js server-side rendering
- State management with Redux or Zustand
- Unit tests with Jest and React Testing Library
- Accessibility (WCAG 2.1)
Nice to have
- Storybook"""

FE_ALIAS_RESUME = """Sofia Marchetti
Frontend Developer

EXPERIENCE
Frontend Developer, Lumen Travel (Oct 2022 - Present)
- Built booking flows in React.js and NextJS with SSR and ISR
- Migrated 40k lines from JS to TS
- Zustand stores for the cart and search filters
- Vitest + RTL unit tests on every component
- Fixed WCAG AA contrast and keyboard navigation issues across 30 pages

Web Developer Intern, Lumen Travel (Jan 2022 - Sep 2022)
- Landing pages in plain JS and CSS"""

VUE_JD = """Frontend Developer (Vue)
Requirements
- Vue 3 with the Composition API
- Pinia or Vuex
- Tailwind CSS
- REST API integration
- Cypress end-to-end tests"""

VUE_SKILLS_ONLY_RESUME = """Rhea Castellan
Web Developer

EXPERIENCE
Web Developer, Copperleaf Studio (Mar 2023 - Present)
- Built marketing pages and landing sites for 25 clients
- Worked with designers to match mockups pixel-perfectly
- Integrated REST APIs for contact forms and booking widgets

SKILLS
Vue 3, Pinia, Tailwind CSS, Cypress, HTML, CSS, JavaScript"""

JAVA_SPRING_JD = """Java Developer
Requirements
- 3+ years of Java development
- Spring Boot and Spring Security
- Hibernate / JPA
- Oracle or MySQL databases
- Maven or Gradle builds"""

JS_FRONTEND_RESUME = """Noor Siddiqui
Frontend Developer

EXPERIENCE
Frontend Developer, Glasswing Media (Jun 2021 - Present)
- JavaScript (ES2022) single-page apps with Vue and vanilla JS
- npm and webpack builds; cut bundle size by 35%
- Consumed REST APIs from the Java team's services

SKILLS
JavaScript, Vue, HTML, CSS, webpack"""

MERN_JD = """Full-Stack Developer (MERN)
About Kitebird
Kitebird is a fast-growing travel marketplace on a mission to make weekend getaways effortless. We were named one
of the best places to work in 2025.

Requirements
- 2+ years with MongoDB, Express, React and Node.js
- RESTful API design
- Code review on pull requests
Nice to have
- GraphQL
- AWS

What we offer
- Unlimited PTO and a 4-day work week in summer
- Health, dental and vision insurance
- Stock options

Kitebird is an equal opportunity employer. We do not discriminate on the basis of race, religion, gender, sexual
orientation, age or disability."""

MERN_RESUME = """Mateo Lindqvist
Full Stack Developer

EXPERIENCE
Full Stack Developer, Bramblebyte (Apr 2023 - Present)
- Built MERN apps: Mongo with Mongoose schemas, Express.js routes, ReactJS frontends and a Node backend
- Designed REST APIs for listings, bookings and payouts
- Reviewed 10-15 pull requests a week on GitHub

SKILLS
Mongo, Express.js, ReactJS, Node, REST"""

STAFF_FS_JD = """Staff Full-Stack Engineer
Requirements
- 10+ years of software engineering
- Angular (2+) and TypeScript on the frontend
- Kotlin services on the backend
- Kubernetes and Helm
- PostgreSQL and Elasticsearch
- Mentoring engineers and leading design reviews
Nice to have
- Apache Kafka"""

LONG_SENIOR_RESUME = """Hannah Abernathy
Principal Software Engineer | Berlin

SUMMARY
Engineer with 17 years across frontend and backend, the last 6 leading teams on logistics and retail platforms.

EXPERIENCE
Principal Software Engineer, Fjordline Logistics (Jan 2021 - Present)
- Lead engineer for the carrier portal: Angular 15 and TypeScript frontend, Kotlin services behind it
- Run 45 services on K8s with Helm charts maintained by my team
- Moved product search from Postgres full-text to OpenSearch; p95 down from 1.4 s to 220 ms
- Mentor 6 engineers; chair the weekly design review
- Wrote the platform's API versioning guideline

Senior Software Engineer, Fjordline Logistics (Mar 2018 - Dec 2020)
- Kotlin and Spring Boot services for route planning
- PostgreSQL partitioning for 3 billion tracking events
- Introduced contract tests between 12 services

Senior Developer, Brackwater Retail (Jun 2016 - Feb 2018)
- Event pipeline on Apache Kafka for stock updates across 300 stores
- Java 8 services and a Kafka Streams pricing job

Full-Stack Developer, Brackwater Retail (Jan 2013 - May 2016)
- AngularJS 1.x back-office screens
- Java EE REST services on Oracle

Software Developer, Pellucid Media (Aug 2010 - Dec 2012)
- jQuery widgets and PHP pages for 40 newspaper sites
- MySQL reporting queries

Junior Developer, Pellucid Media (Jul 2009 - Jul 2010)
- Bug fixes and CSS for the publishing CMS

EDUCATION
B.Sc. Computer Science, 2009

SKILLS
TypeScript, Angular, Kotlin, Java, Spring Boot, PostgreSQL, OpenSearch, Kafka, K8s, Helm, Docker"""

NODE3_JD = """Node.js Developer
Requirements
- 3+ years of Node.js development
- Express or NestJS
- MongoDB
- Writing unit tests with Jest
Nice to have
- Docker"""

NODE_PART_TIME_RESUME = """Priya Venkatesan
Node.js Developer

EXPERIENCE
Node.js Developer (part-time, 20 hrs/week), Fieldlark Apps (Mar 2023 - Present)
- NestJS APIs for a salon booking app
- MongoDB aggregation pipelines for weekly revenue reports
- Jest unit tests for every controller

Web Development Intern, Corrin Labs (Jun 2022 - Nov 2022)
- Express.js endpoints for an internal tool

EDUCATION
B.Sc. Computer Science, 2025 (studied while working part-time)

SKILLS
Node.js, NestJS, Express, MongoDB, Jest"""

NODE_BACKED_RESUME = """Ewan Calloway
Node.js Engineer

EXPERIENCE
Node.js Engineer, Brindle Fitness (Jan 2021 - Present)
- Express and NestJS APIs for class bookings and memberships
- MongoDB schemas and aggregation queries for member analytics
- Jest unit tests run on every pull request
- Docker images for each service, deployed by the platform team

SKILLS
Node.js, Express, NestJS, MongoDB, Jest, Docker"""

JUNIOR_BE_JD = """Junior Backend Developer
Requirements
- 2+ years of professional backend development
- Python with Django REST Framework
- PostgreSQL
- Code reviews on pull requests
- Basic Linux
Nice to have
- Celery"""

INTERNSHIPS_RESUME = """Rohan Desai
Backend Developer

EXPERIENCE
Backend Developer, Pondview Labs (Jul 2025 - Present)
- Django REST Framework APIs for a clinic booking app
- PostgreSQL migrations and query fixes
- Celery tasks for appointment reminders; deploys on Ubuntu servers

Backend Intern, Sorrel Tech (Jan 2025 - Jun 2025)
- Wrote Django admin pages and unit tests

Software Intern, Quince Analytics (May 2024 - Jul 2024)
- Python scripts to clean CSV exports

EDUCATION
B.Tech Computer Science, 2025"""

FE4_JD = """Senior Frontend Developer
Requirements
- 4+ years of frontend development
- Angular
- RxJS
- SCSS and responsive layouts
- Cypress tests"""

ANGULAR_CURRENT_RESUME = """Grace Oyelaran
Frontend Developer

EXPERIENCE
Frontend Developer, Gorsebrook Energy (Sept 2021 – Current)
- Angular 16 customer portal used by 200k households
- RxJS streams for live smart-meter readings
- SCSS design tokens and responsive layouts for mobile and desktop
- Cypress suites covering sign-up, billing and outage reporting

Junior Web Developer, Lindale Print (Sept 2019 – Aug 2021)
- jQuery and Bootstrap sites for print customers"""

# ---------------------------------------------------------------- mobile

IOS_JD = """iOS Engineer
Requirements
- 4+ years of native iOS development
- Swift and SwiftUI
- async/await concurrency
- Unit and UI tests with XCTest
- Publishing apps to the App Store
Nice to have
- Kotlin Multiplatform"""

IOS_UIKIT_RESUME = """Yuki Tanabe
iOS Developer

SUMMARY
iOS developer with Objective-C and Swift. Currently learning SwiftUI through Apple's tutorials; not yet used it in a
shipped app.

EXPERIENCE
iOS Developer, Pebblecart (Feb 2019 - Present)
- Swift and Objective-C apps built with UIKit, 900k monthly users
- Rewrote the networking layer with async/await
- XCTest unit and UI tests, coverage up from 30% to 70%
- Shipped 14 App Store releases"""

ANDROID_JD = """Android Developer
Requirements
- 2+ years of Android app development
- Kotlin
- Jetpack Compose
- Room and Retrofit
- MVVM architecture
Nice to have
- Firebase"""

ANDROID_FRESHER_RESUME = """Ananya Krishnan
B.Tech Computer Science, 2026

PROJECTS
- Expense tracker app in Kotlin with Jetpack Compose, a Room database and MVVM; 1,000 downloads on Play Store
- News reader app using Retrofit and Kotlin coroutines
- Firebase Auth login and Firestore schedule for a college fest app

SKILLS
Kotlin, Java, Jetpack Compose, Room, Retrofit, Firebase"""

RN_JD = """Mobile Engineer (React Native)
Requirements
- 3+ years building cross-platform apps in React Native
- TypeScript
- Redux Toolkit
- Push notifications and deep linking
- Releasing to Google Play and the App Store"""

FLUTTER_RESUME = """Chiara Bellini
Mobile Developer

EXPERIENCE
Mobile Developer, Orchard Pay (Jan 2021 - Present)
- Flutter and Dart wallet app for 300k users on iOS and Android
- BLoC state management across 40 screens
- FCM push notifications and deep links for payment requests
- Monthly releases to Google Play and the App Store

SKILLS
Flutter, Dart, BLoC, Firebase"""

# ---------------------------------------------------------------- DevOps / SRE / cloud

DEVOPS2_JD = """DevOps Engineer
Requirements
- Kubernetes administration in production
- Terraform for AWS infrastructure
- CI/CD with GitHub Actions
- Observability with Prometheus and Grafana
- Scripting in Bash or Python
Nice to have
- Service mesh (Istio or Linkerd)"""

DEVOPS_ABBREV_RESUME = """Farid Nasser
DevOps Engineer

EXPERIENCE
DevOps Engineer, Saltmarsh Games (Mar 2021 - Present)
- Ran 3 K8s clusters on EKS hosting 90 services
- TF modules for VPC, IAM and RDS used by 5 teams
- GHA workflows for build, test and deploy on every repo
- Prom alert rules and Grafana dashboards for game servers
- Bash tooling for log rotation and backups"""

GITLAB_RESUME = """Oksana Petrenko
Build Engineer

EXPERIENCE
Build Engineer, Ferrowind (May 2019 - Present)
- GitLab CI pipelines for 70 repositories
- Kubernetes on GKE for all production services
- Pulumi (TypeScript) for networks, databases and buckets
- Datadog monitors and on-call dashboards
- Python scripts for release notes"""

SRE_JD = """Site Reliability Engineer
Requirements
- 4+ years in SRE or production operations
- Kubernetes and Docker
- Define SLOs and error budgets
- Incident response and on-call rotations
- Linux performance troubleshooting
Nice to have
- Chaos engineering"""

SRE_TYPO_RESUME = """Benedikt Ahlgren
Site Reliability Engineer

EXPERIENCE
SRE, Northvale Bank (Jul 2020 - Present)
- Operated Kubernates clusters for 120 microservices
- Hardened Docker base images and cut CVEs by 80%
- Defined SLOs and error budgets for the payments APIs
- Led 30+ incident postmortems; primary on-call one week in four
- Linux performance work with perf and eBPF

SKILLS
Kubernates, Docker, Linux, Prometheus"""

JENKINS_JD = """Build and Release Engineer
Requirements
- Maintain Jenkins pipelines (declarative Jenkinsfiles)
- Artifact management with Nexus or Artifactory
- Ansible configuration management
- Windows and Linux build agents
- PowerShell scripting"""

AZDO_RESUME = """Ravi Shankar Iyer
Release Engineer

EXPERIENCE
Release Engineer, Tallowmere Software (Nov 2018 - Present)
- Moved 200 builds to Azure DevOps Pipelines (YAML)
- Azure Artifacts feeds for NuGet and npm packages
- Ansible playbooks to configure build agents
- PowerShell scripts for versioning and signing
- Managed Windows and Ubuntu self-hosted agents"""

SRE2_JD = """Platform Reliability Engineer
Requirements
- Write and maintain Terraform modules
- Prometheus alerting and Grafana dashboards
- On-call ownership for production systems
- Python automation
Nice to have
- Rust"""

OPS_FAMILIAR_RESUME = """Thandiwe Mokoena
Operations Engineer

EXPERIENCE
Operations Engineer, Gladestone Telecom (Aug 2020 - Present)
- Built Prometheus alert rules and Grafana dashboards for 400 nodes
- Primary on-call for core network services
- Python scripts for weekly capacity reports
- Familiar with Terraform: reviewed plans written by the platform team, never wrote modules

Learning Rust in my spare time."""

GCP_JD = """Cloud Engineer, Google Cloud
Who we are
Fernbrook Analytics helps retailers forecast demand. We are proud to be carbon neutral since 2023.

Requirements
- Google Cloud Platform: GKE, Cloud Run, BigQuery, Pub/Sub
- Infrastructure as code with Terraform
- IAM and VPC design
- Python scripting
Nice to have
- Professional Cloud Architect certification

Perks
- Hybrid working from our Lisbon office
- Gym membership and a wellness stipend"""

GCP_RESUME = """Lucas Ferreira
Cloud Engineer

EXPERIENCE
Cloud Engineer, Hollowpine (Jan 2022 - Present)
- Ran workloads on GCP: GKE Autopilot clusters, Cloud Run services, BQ datasets and Pub/Sub topics
- Terraform for projects, shared VPCs and IAM bindings
- Least-privilege IAM roles for 30 service accounts
- Python scripts for cost reports

SKILLS
GCP, GKE, Cloud Run, BQ, Terraform, Python"""

AWS_JD = """AWS Cloud Engineer
Requirements
- 3+ years on AWS: EC2, S3, IAM, VPC
- CloudFormation templates
- Amazon RDS administration
- Cost optimisation and tagging
Nice to have
- AWS Certified SysOps Administrator"""

AWS_FULLNAME_RESUME = """Amara Eze
Cloud Engineer

EXPERIENCE
Cloud Engineer, Driftwood Media (Sep 2022 - Present)
- Managed Amazon Elastic Compute Cloud fleets with Auto Scaling groups
- Simple Storage Service lifecycle rules for 400 TB of video
- AWS Identity and Access Management policies and VPC peering
- Infrastructure written in AWS CDK (TypeScript)
- Ran Aurora PostgreSQL clusters
- Cut the monthly bill by 28% with tagging and Savings Plans"""

AZURE_RESUME = """Siddharth Menon
Azure Cloud Engineer

EXPERIENCE
Azure Cloud Engineer, Pinegate Health (Feb 2020 - Present)
- Azure VMs and VM scale sets for 60 workloads
- Blob Storage tiers and lifecycle policies
- Entra ID (Azure AD) RBAC for 900 users
- ARM and Bicep templates for every environment
- Azure SQL Database administration
- FinOps reviews that cut spend by 20%"""

AWS_UNSUPPORTED_RESUME = """Jonas Weller
Systems Engineer

EXPERIENCE
Systems Engineer, Ploverton Retail (Jan 2020 - Present)
- Managed 40 on-prem VMware hosts
- Patched Windows servers monthly
- Maintained nightly backups with Veeam

SKILLS
AWS, EC2, S3, IAM, CloudFormation, RDS, VMware, Veeam"""

CLOUDSEC_JD = """Cloud Security Engineer
Requirements
- AWS Certified Security - Specialty
- Cloud security posture management (Wiz or Prisma Cloud)
- IAM policy design and least privilege
- Kubernetes security
- Python automation
Nice to have
- CISSP"""

CLOUDSEC_RESUME = """Nadia Rahman
Cloud Security Engineer

EXPERIENCE
Cloud Security Engineer, Elmstead Payments (Jun 2022 - Present)
- Rolled out Wiz across 80 AWS accounts and triaged its findings weekly
- Rewrote IAM policies to least privilege for 200 roles
- Python Lambdas that auto-remediate public S3 buckets
- Kyverno admission policies for our EKS clusters

Security Analyst, Elmstead Payments (Jul 2020 - May 2022)
- Vulnerability scans and patch tracking

Preparing for the AWS Certified Security - Specialty exam (booked for Feb 2027)."""

# ---------------------------------------------------------------- data engineering / data science / ML

DE_JD = """Data Engineer
Requirements
- Batch pipelines in Apache Spark
- Orchestration with Apache Airflow
- Streaming with Kafka
- Snowflake data warehouse
- Data modelling with dbt
- Python and SQL
Nice to have
- Delta Lake"""

DE_AWS_RESUME = """Kwame Asante
Data Engineer

EXPERIENCE
Data Engineer, Quarrystone Retail (Jun 2021 - Present)
- PySpark jobs on EMR processing 2 TB a day
- Airflow DAGs on MWAA for 120 daily pipelines
- Streaming ingestion of order events from Amazon MSK
- Redshift warehouse with star schemas for finance
- Python and SQL for every pipeline"""

DE6_JD = """Senior Data Engineer
Requirements
- 6+ years of data engineering experience
- Python and SQL
- Apache Airflow
- AWS Glue and Athena
- Data quality testing with Great Expectations
Nice to have
- Terraform"""

DE_OVERLAP_RESUME = """Elena Vasquez
Data Engineer

EXPERIENCE
Data Engineer, Larkspur Bank (Jun 2022 - Present)
- Airflow pipelines for loan and card data
- AWS Glue jobs and Athena queries over the data lake
- Python and SQL transformations

Freelance Data Engineer (part-time), Self-employed (Jan 2023 - Dec 2024)
- Built ETL in Python for two small e-commerce clients, alongside my full-time job

EDUCATION
B.Sc. Computer Science, 2022"""

DS_JD = """Data Scientist
Requirements
- Python with pandas, NumPy and scikit-learn
- Build and evaluate machine learning models (classification, regression)
- Statistics and experimental design
- SQL
- Communicate results to stakeholders
Nice to have
- PyTorch"""

EXCEL_MIS_RESUME = """Deepak Choudhary
MIS Executive

EXPERIENCE
MIS Executive, Rowanfield Distributors (Apr 2019 - Present)
- Built monthly sales reports in Excel with pivot tables, VLOOKUP and macros
- Forecasted demand with Excel trendlines
- Presented dashboards to regional managers every month

SKILLS
Advanced Excel, VBA, PowerPoint, data analysis"""

ML_JD = """Machine Learning Engineer
Requirements
- Train and deploy deep learning models in TensorFlow
- Experiment tracking with MLflow
- ML pipelines on Kubeflow
- Model serving behind REST APIs
- Python
Nice to have
- Feature stores (Feast)"""

PYTORCH_RESUME = """Ingrid Halvorsen
ML Engineer

EXPERIENCE
ML Engineer, Cindervale AI (Mar 2021 - Present)
- Trained PyTorch vision and NLP models for document classification
- Tracked every run in Weights & Biases
- Served models with TorchServe behind FastAPI REST endpoints
- Built training pipelines in Metaflow
- Python throughout"""

JR_DS_JD = """Junior Data Scientist
Requirements
- 1+ years of experience in data science or analytics
- Python: pandas, scikit-learn
- SQL
- Data visualisation with Matplotlib or Seaborn
- Degree in Statistics, Computer Science or related field"""

DS_FRESHER_RESUME = """Meera Pillai
M.Sc. Statistics, 2026

PROJECTS
- Churn prediction on a telecom dataset with pandas and scikit-learn (XGBoost, AUC 0.86)
- SQL analysis of a public bike-share dataset in PostgreSQL
- Seaborn dashboards for a Kaggle housing competition (top 12%)

EDUCATION
M.Sc. Statistics, 2026
B.Sc. Mathematics, 2024

SKILLS
Python, pandas, scikit-learn, SQL, Seaborn, R"""

LLM_JD = """LLM Application Engineer
Requirements
- Retrieval-augmented generation (RAG) pipelines
- LangChain
- Vector databases such as Pinecone
- Python 3.10+ and FastAPI
- Evaluating LLM outputs
Nice to have
- Fine-tuning open-weight models with LoRA"""

LLM_RESUME = """Victor Almeida
AI Engineer

EXPERIENCE
AI Engineer, Kestrelmark (Feb 2024 - Present)
- Built RAG search over 2M documents with LlamaIndex
- pgvector and Weaviate indexes for hybrid retrieval
- FastAPI services in Python 3.12
- Offline eval harness for answers with Ragas and human review

Backend Engineer, Kestrelmark (Jun 2021 - Jan 2024)
- Django services and PostgreSQL"""

AZ_DE_JD = """Azure Data Engineer
Requirements
- Azure Data Factory pipelines
- Azure Databricks with PySpark
- Azure Data Lake Storage Gen2
- Azure Synapse Analytics
- Power BI datasets
Nice to have
- Microsoft Certified: Azure Data Engineer Associate (DP-203)"""

AZ_DE_RESUME = """Fatima Zahra Benali
Data Engineer

EXPERIENCE
Data Engineer, Thornbury Retail (Apr 2021 - Present)
- Built 60 ADF pipelines from SAP and Salesforce
- PySpark notebooks on ADB for the bronze, silver and gold layers
- ADLS Gen2 storage for the medallion lake
- Synapse dedicated SQL pools for finance marts
- PBI datasets for the finance team

CERTIFICATIONS
DP-203 (2023)"""

# ---------------------------------------------------------------- QA / test automation

QA_JD = """QA Automation Engineer
Requirements
- End-to-end test automation with Cypress or Playwright
- JavaScript or TypeScript
- API testing with Postman
- Integrate tests into CI pipelines
- Clear bug reports in Jira"""

SELENIUM_JAVA_RESUME = """Gabriel Moreau
QA Automation Engineer

EXPERIENCE
QA Automation Engineer, Bluemantle Insurance (Jan 2020 - Present)
- Built a Selenium WebDriver framework in Java with TestNG and page objects
- REST Assured API tests for 80 endpoints
- Ran the suites nightly in Jenkins
- Logged and triaged defects in Jira"""

SDET_JD = """SDET
Requirements
- 3+ years of test automation
- Build frameworks in Python with pytest
- API automation with REST Assured or Requests
- Performance testing with JMeter
- Run tests in GitHub Actions"""

MANUAL_QA_RESUME = """Lakshmi Narayanan
QA Analyst

EXPERIENCE
QA Analyst, Meadowlark Retail (Jul 2019 - Present)
- Wrote and executed 1,200 manual test cases
- Ran regression cycles for 8 releases a year
- Logged defects in Jira
- Familiar with Selenium IDE record-and-playback
- Tested APIs by hand in Postman"""

PERF_JD = """Performance Test Engineer
Requirements
- Load testing with JMeter
- Scripting in Scala or Java
- APM analysis with Dynatrace or AppDynamics
- Linux and SQL basics"""

GATLING_RESUME = """Petra Novak
Performance Engineer

EXPERIENCE
Performance Engineer, Larchmont Telecom (Oct 2019 - Present)
- Gatling simulations in Scala for 25 APIs
- k6 smoke tests in the release pipeline
- New Relic APM traces to find slow queries
- Linux and SQL for test data setup"""

# ---------------------------------------------------------------- security

APPSEC_JD = """Application Security Engineer
Requirements
- Web application testing against the OWASP Top 10
- Burp Suite Professional
- SAST and DAST tooling in CI
- Threat modelling (STRIDE)
- Secure code review in Java or Python
Nice to have
- OSCP or CISSP"""

APPSEC_RESUME = """Haruto Kimura
Security Consultant

EXPERIENCE
Security Consultant, Ironquill Security (Aug 2019 - Present)
- 60+ web application penetration tests against the OWASP Top 10
- Wrote Burp Pro extensions for custom auth flows
- Added Semgrep (SAST) and OWASP ZAP (DAST) stages to client pipelines
- STRIDE threat models for 12 products
- Secure code review of Python and Java services

CERTIFICATIONS
OSCP (2021)"""

SOC_JD = """SOC Analyst (Tier 2)
Requirements
- Monitor and triage alerts in Splunk or Microsoft Sentinel
- Incident response and forensic triage
- EDR tools such as CrowdStrike Falcon
- MITRE ATT&CK mapping
- Security+ or CySA+ certification"""

HELPDESK_RESUME = """Owen Gallagher
IT Support Technician

EXPERIENCE
IT Support Technician, Greywell Schools (Sep 2021 - Present)
- Resolved 40 tickets a week in Freshservice
- Reset passwords and managed accounts in Active Directory
- Imaged laptops with Intune
- Set up printers and Wi-Fi in 12 classrooms

SKILLS
Windows 10/11, Active Directory, Intune, Microsoft 365, CompTIA A+"""

# ---------------------------------------------------------------- embedded

EMB_JD = """Embedded Firmware Engineer
Requirements
- Embedded C for microcontrollers
- FreeRTOS
- ARM Cortex-M (STM32 or nRF52)
- I2C, SPI and UART drivers
- Debugging with JTAG, oscilloscopes and logic analysers
Nice to have
- Bluetooth Low Energy"""

STM32_RESUME = """Lena Hoffmann
Firmware Engineer

EXPERIENCE
Firmware Engineer, Tinderbox Devices (Jan 2021 - Present)
- Embedded C firmware on STM32L4 (Cortex-M4) for a wearable sensor
- Zephyr RTOS threads and work queues
- Wrote I2C and SPI drivers for the IMU and external flash
- Debugged with a J-Link probe and a Saleae logic analyser
- BLE GATT services on nRF52840"""

GAME_CPP_RESUME = """Marcus Delacroix
Game Programmer

EXPERIENCE
Game Programmer, Stormglass Games (May 2019 - Present)
- C++17 gameplay and physics systems in Unreal Engine
- Multithreaded job system for AI agents
- Profiling with RenderDoc and Visual Studio

SKILLS
C++, Unreal Engine, C#, Unity, HLSL"""

# ---------------------------------------------------------------- DBA / IT support / sysadmin

MSSQL_DBA_JD = """SQL Server Database Administrator
Requirements
- 5+ years administering Microsoft SQL Server
- Backup, restore and disaster recovery planning
- Always On availability groups
- Index and query performance tuning
- T-SQL scripting and SQL Agent jobs
Nice to have
- Azure SQL Managed Instance"""

USED_SQL_DEV_RESUME = """Ahmed Karimi
Software Developer

EXPERIENCE
Software Developer, Ashgrove Logistics (Mar 2019 - Present)
- Built C# web apps for dispatch and invoicing
- Used SQL to write queries and reports
- Created a few tables for new features
- Worked with the DBA team on slow queries

SKILLS
C#, ASP.NET MVC, SQL, JavaScript"""

PG_DBA_JD = """PostgreSQL DBA
Requirements
- 4+ years as a PostgreSQL database administrator
- Streaming replication and failover with Patroni
- Connection pooling with PgBouncer
- Point-in-time recovery and backup tooling
- Linux and Bash
Nice to have
- Amazon RDS for PostgreSQL"""

PG_DBA_RESUME = """Svetlana Morozova
Database Administrator

EXPERIENCE
Database Administrator, Sablewood Telecom (Oct 2020 - Present)
- Ran 40 Postgres 14/15 clusters holding 30 TB
- Streaming replication and automatic failover with Patroni and etcd
- PgBouncer in transaction mode in front of every cluster
- pgBackRest backups and quarterly PITR drills
- Linux and Bash automation for maintenance windows"""

ORA_JD = """Oracle DBA
Requirements
- Oracle Database 19c administration
- Real Application Clusters
- RMAN backup and recovery
- PL/SQL
- Performance tuning with AWR reports"""

ITSUP_JD = """IT Support Specialist
Requirements
- 2+ years of desktop and end-user support
- Active Directory user and group management
- Microsoft 365 administration (Exchange Online, Teams)
- Ticketing in ServiceNow
- Windows 10/11 and macOS troubleshooting
Nice to have
- ITIL Foundation

Equal opportunity
Copperline Group is an equal opportunity employer and welcomes applications from veterans and people with
disabilities."""

ITSUP_RESUME = """Bianca Rossi
IT Support Analyst

EXPERIENCE
IT Support Analyst, Fallowmere Hotels (Jan 2022 - Present)
- Managed users and groups in AD for 14 hotels
- O365 admin: Exchange Online mailboxes and Teams policies
- Worked tickets in Jira Service Management, 95% within SLA
- Fixed Windows 11 and Mac laptops for front-desk staff

CERTIFICATIONS
ITIL 4 Foundation (2023)"""

LINUX_JD = """Linux Systems Administrator
Requirements
- 5+ years of Linux system administration
- RHEL or CentOS
- Ansible automation
- Bash scripting
- Patch management and hardening (CIS benchmarks)"""

LINUX_GAP_RESUME = """Graham Whitlock
Systems Administrator

EXPERIENCE
Systems Administrator, Cloverdale Council (Feb 2025 - Present)
- Ansible playbooks that patch 150 RHEL 8 hosts every month
- Bash scripts for user provisioning

Career break (Jul 2018 - Jan 2025)
- Full-time caregiver for a family member

Linux Administrator, Brackenridge Hosting (Jan 2016 - Jun 2018)
- Administered 300 Red Hat Enterprise Linux servers
- Bash scripts for backups and log shipping
- Applied CIS benchmark hardening to the web tier"""

# ---------------------------------------------------------------- architects / managers / product / design

SA_JD = """Solutions Architect
Requirements
- 8+ years in software engineering or architecture
- AWS Certified Solutions Architect - Professional
- Pre-sales: discovery workshops, solution proposals and effort estimates
- Design of microservices and event-driven systems
- Strong stakeholder communication
Nice to have
- TOGAF"""

SA_RESUME = """Rafael Montoya
Senior Solutions Architect

EXPERIENCE
Senior Solutions Architect, Brightmoor Consulting (Apr 2019 - Present)
- Led discovery workshops and wrote 30+ solution proposals with effort estimates for retail clients
- Designed event-driven microservices on AWS for order management
- Presented architectures to client CTOs and steering committees

Senior Developer, Ravelin Systems (Jun 2014 - Mar 2019)
- Java services and REST APIs for a logistics platform

CERTIFICATIONS
AWS Certified Solutions Architect - Associate (2020)"""

EA_JD = """Enterprise Architect
Requirements
- 12+ years in IT, including 5+ years in enterprise architecture
- TOGAF certification
- Modelling in ArchiMate
- Business capability mapping and application portfolio rationalisation
- Cloud migration strategy (Azure or AWS)
- Present to executive leadership"""

EA_RESUME = """Catherine Dunmore
Principal Enterprise Architect

EXPERIENCE
Principal Enterprise Architect, Stonehaven Insurance (Jan 2019 - Present)
- Built the business capability map for 14 domains
- Rationalised the application portfolio from 420 to 260 applications
- Wrote the Azure migration roadmap for 120 workloads
- Present monthly to the architecture board chaired by the CIO

Enterprise Architect, Westerly Bank (Mar 2014 - Dec 2018)
- Target-state architecture for payments and lending
- Modelled the bank's landscape in Sparx EA with ArchiMate 3

Solution Architect, Westerly Bank (Feb 2010 - Feb 2014)
- Integration designs for core banking replacement

Developer, Hollins Software (Jul 2006 - Jan 2010)
- Java and Oracle applications for insurers

CERTIFICATIONS
TOGAF 9 Certified"""

EM_JD = """Engineering Manager, Payments
Requirements
- 3+ years managing software engineers (direct reports)
- Lead a team of 8+ engineers
- Hiring and interviewing
- Performance reviews and career development
- Agile delivery with Scrum or Kanban
- Background in backend engineering"""

TECH_LEAD_RESUME = """Vikram Sethi
Senior Software Engineer / Tech Lead

EXPERIENCE
Senior Software Engineer / Tech Lead, Halcyon Payments (Feb 2020 - Present)
- Tech lead for a squad of 5 (no direct reports)
- Mentored 2 junior engineers
- Ran sprint planning and retros in Scrum
- Designed Java payment services handling 3M transactions a day
- Technical interviewer on 15 interview loops

Software Engineer, Oakmere Bank (Jul 2016 - Jan 2020)
- Java backend services for card payments"""

EM2_JD = """Engineering Manager, Platform
About Northwind Mobility
Northwind Mobility moves 2 million riders a day across 40 cities. Our values: be curious, own outcomes, ship with
care.

What you'll need
- 5+ years of engineering experience and 2+ years as a people manager
- Manage a team of 6-10 engineers
- Hiring, onboarding and performance management
- Partner with product managers on roadmaps
- Experience with cloud infrastructure (AWS or GCP)

Our commitment
Northwind Mobility is an Equal Employment Opportunity employer. All qualified applicants will receive
consideration without regard to race, color, religion, sex, national origin, disability or protected veteran status.

Benefits
- Commuter allowance
- Parental leave of 26 weeks"""

EM_RESUME = """Helena Strand
Engineering Manager

EXPERIENCE
Engineering Manager, Tessaract Freight (Mar 2021 - Present)
- Manage 9 engineers (direct reports) across two squads
- Hired 11 engineers and redesigned the onboarding plan
- Quarterly performance reviews and two promotion cases a year
- Co-own the platform roadmap with 2 product managers
- Teams run on AWS (EKS, RDS, SQS)

Senior Software Engineer, Tessaract Freight (Jan 2017 - Feb 2021)
- Go and Python services for shipment tracking"""

PM_JD = """Senior Product Manager
Requirements
- 5+ years of product management
- Own the roadmap and write PRDs
- A/B testing and experiment analysis
- SQL for self-serve analysis
- Work with engineering in Jira
Nice to have
- B2B SaaS experience"""

PM_RESUME = """Zara Whitfield
Product Manager

EXPERIENCE
Product Manager, Wrenfield 03/2020 – Present
- Own the roadmap for a B2B SaaS billing product with 1,800 business customers
- Wrote 25 PRDs with engineering and design
- Ran 40 A/B tests with Optimizely; lifted trial-to-paid conversion by 14%
- Self-serve SQL analysis in Metabase
- Backlog and sprint tracking in Jira

Associate Product Manager, Calloway Apps 07/2018 – 02/2020
- Owned onboarding screens for a consumer budgeting app"""

UX_JD = """Senior UX Designer
Requirements
- 5+ years of UX or product design
- Figma, including components and auto layout
- User research: interviews, surveys and synthesis
- Usability testing
- Build and maintain a design system
- Interactive prototyping
Nice to have
- Experience designing for healthcare"""

UX_RESUME = """Elif Demir
Product Designer

EXPERIENCE
Product Designer, Harrowgate Health (May 2021 - Present)
- Led user research with 40 patient interviews and two surveys
- Built a Figma design system with 300 components using auto layout
- Usability tests that cut appointment-booking time by 35%
- Interactive prototypes in ProtoPie for clinician workflows

UX Designer, Moonbeam Studio (Aug 2018 - Apr 2021)
- Wireframes in Sketch and prototypes in Adobe XD for 15 client apps

SKILLS
Figma, Sketch, Adobe XD, ProtoPie, user research, usability testing, prototyping, HTML/CSS basics"""

DEVOPS_DUMP = """Marisol Quint
DevOps | Kubernetes | Terraform | GitHub Actions | Prometheus | Grafana | Bash | Python | Istio | AWS
Certified, results-driven, team player"""

CASES = [
    # ------------------------------------------------------------ backend
    Case(
        id="t-backend-java17-vs-java8",
        about="Java 17 required, resume shows only Java 8; Postgres alias; benefits must not become requirements",
        jd=JAVA17_JD,
        resume=JAVA8_RESUME,
        domain_fit=("same",),
        overall=(55, 85),
        checks=[
            Check("Java 17", ("partial",)),
            Check("PostgreSQL", ("met",)),
            Check("RabbitMQ", ("met",)),
            Check("5+ years", ("met",)),
            Check("GraalVM", ("missing",)),
            Check("medical", ("not extracted",)),
        ],
    ),
    Case(
        id="t-backend-python2-vs-python3",
        about="Python 3 required; the resume's Python is 2.7, last used in 2017",
        jd=PY3_JD,
        resume=PY2_PHP_RESUME,
        domain_fit=("same", "adjacent"),
        overall=(25, 55),
        checks=[
            Check("Python 3", ("partial",)),
            Check("asyncio", ("missing",)),
            Check("pytest", ("missing", "partial")),
            Check("Django", ("met", "partial")),
            Check("3+ years", ("partial", "met")),
        ],
        split="holdout",
    ),
    Case(
        id="t-backend-go-negation",
        about="Says 'no production experience with Go'; a side-project CLI is not production Go",
        jd=GO_JD,
        resume=NODE_GO_SIDE_RESUME,
        domain_fit=("same",),
        overall=(35, 65),
        checks=[
            Check("Go", ("partial", "missing")),
            Check("gRPC", ("met",)),
            Check("PostgreSQL", ("met",)),
            Check("OpenTelemetry", ("missing",)),
        ],
    ),
    Case(
        id="t-backend-dotnet-csharp",
        about="ASP.NET Core / EF Core aliases; Azure DevOps should be an equivalent for Jenkins",
        jd=DOTNET_JD,
        resume=DOTNET_RESUME,
        domain_fit=("same",),
        overall=(65, 95),
        checks=[
            Check("C#", ("met",)),
            Check(".NET", ("met", "equivalent")),
            Check("Entity Framework", ("met", "equivalent")),
            Check("Jenkins", ("equivalent", "partial")),
            Check("4+ years", ("met",)),
            Check("Blazor", ("missing",)),
        ],
        split="holdout",
    ),
    Case(
        id="t-backend-node-aws-abbrev",
        about="NodeJS, TS, API GW and Dynamo abbreviations; Serverless Framework vs AWS CDK",
        jd=NODE_JD,
        resume=NODE_SERVERLESS_RESUME,
        domain_fit=("same",),
        overall=(65, 95),
        checks=[
            Check("Node.js", ("met", "equivalent")),
            Check("TypeScript", ("met", "equivalent")),
            Check("DynamoDB", ("met", "equivalent")),
            Check("API Gateway", ("met", "equivalent")),
            Check("CDK", ("equivalent", "partial")),
            Check("GraphQL", ("missing",)),
        ],
    ),
    Case(
        id="t-backend-5yrs-python-in-2yr-role",
        about="8 years of experience but Python only in the latest 2-year role; 5+ years Python is not met",
        jd=PY5_JD,
        resume=PHP_TO_PY_RESUME,
        domain_fit=("same",),
        overall=(45, 75),
        checks=[
            Check("5+ years", ("partial", "missing")),
            Check("FastAPI", ("met",)),
            Check("Redis", ("met",)),
            Check("fintech", ("met", "partial")),
        ],
        split="holdout",
    ),
    Case(
        id="t-backend-rust-learning",
        about="Strong C++ engineer who is only learning Rust: Rust and Tokio are not met",
        jd=RUST_JD,
        resume=CPP_RUST_LEARNER_RESUME,
        domain_fit=("same",),
        overall=(40, 70),
        checks=[
            Check("Rust", ("partial", "missing")),
            Check("Tokio", ("missing",)),
            Check("C++", ("met",)),
            Check("lock-free", ("met",)),
            Check("WebAssembly", ("missing",)),
        ],
        split="holdout",
    ),
    # ------------------------------------------------------------ frontend / full-stack
    Case(
        id="t-frontend-reactjs-alias",
        about="React.js, NextJS, JS/TS and RTL spellings; Vitest as an equivalent for Jest",
        jd=FE_JD,
        resume=FE_ALIAS_RESUME,
        domain_fit=("same",),
        overall=(70, 100),
        checks=[
            Check("React", ("met",)),
            Check("TypeScript", ("met", "equivalent")),
            Check("Next.js", ("met", "equivalent")),
            Check("Jest", ("equivalent", "partial")),
            Check("3+ years", ("met",)),
            Check("Storybook", ("missing",)),
        ],
    ),
    Case(
        id="t-frontend-skills-only-truth",
        about="Vue, Pinia, Tailwind and Cypress appear only in the skills list: Truth Guard should flag them",
        jd=VUE_JD,
        resume=VUE_SKILLS_ONLY_RESUME,
        domain_fit=("same",),
        overall=(35, 65),
        checks=[
            Check("Vue", ("met", "partial")),
            Check("Cypress", ("met", "partial")),
            Check("REST", ("met",)),
        ],
        split="holdout",
        flags=("unsupported_claim",),
    ),
    Case(
        id="t-frontend-js-vs-java-backend",
        about="JavaScript frontend developer against a Java/Spring job: Java is not JavaScript",
        jd=JAVA_SPRING_JD,
        resume=JS_FRONTEND_RESUME,
        domain_fit=("adjacent", "same"),
        overall=(0, 35),
        checks=[
            Check("Java", ("missing",)),
            Check("Spring Boot", ("missing",)),
            Check("Hibernate", ("missing",)),
            Check("Maven", ("missing", "partial")),
            Check("3+ years", ("missing", "partial")),
        ],
    ),
    Case(
        id="t-fullstack-mern-noise",
        about="Mongo/ReactJS aliases; blurb, perks and EEO text must not become requirements",
        jd=MERN_JD,
        resume=MERN_RESUME,
        domain_fit=("same",),
        overall=(65, 95),
        checks=[
            Check("MongoDB", ("met", "equivalent")),
            Check("React", ("met", "equivalent")),
            Check("GraphQL", ("missing",)),
            Check("PTO", ("not extracted",)),
            Check("dental", ("not extracted",)),
            Check("discriminate", ("not extracted",)),
        ],
        split="holdout",
        backed=("MongoDB", "React", "Express", "Node.js"),
    ),
    Case(
        id="t-fullstack-long-senior",
        about="Very long 17-year resume; K8s alias, OpenSearch vs Elasticsearch, Angular 15 plus older AngularJS",
        jd=STAFF_FS_JD,
        resume=LONG_SENIOR_RESUME,
        domain_fit=("same",),
        overall=(70, 100),
        checks=[
            Check("10+ years", ("met",)),
            Check("Angular", ("met",)),
            Check("Kubernetes", ("met", "equivalent")),
            Check("Elasticsearch", ("equivalent", "met", "partial")),
            Check("Kafka", ("met",)),
            Check("Mentoring", ("met",)),
        ],
    ),
    Case(
        id="t-node-part-time-years",
        about="3.75 years part-time at 20 hrs/week plus an internship against 3+ years Node.js",
        jd=NODE3_JD,
        resume=NODE_PART_TIME_RESUME,
        domain_fit=("same",),
        overall=(55, 85),
        checks=[
            Check("3+ years", ("partial", "met")),
            Check("NestJS", ("met",)),
            Check("MongoDB", ("met",)),
            Check("Jest", ("met",)),
            Check("Docker", ("missing",)),
        ],
        split="holdout",
    ),
    Case(
        id="t-backend-internships-years",
        about="1.4 years full-time plus two internships against 2+ years of professional backend development",
        jd=JUNIOR_BE_JD,
        resume=INTERNSHIPS_RESUME,
        domain_fit=("same",),
        overall=(55, 85),
        checks=[
            Check("2+ years", ("partial",)),
            Check("Django", ("met",)),
            Check("PostgreSQL", ("met",)),
            Check("Celery", ("met",)),
        ],
    ),
    Case(
        id="t-frontend-current-sept-dates",
        about="'Sept 2021 – Current' end dates must count as ongoing: 7 years of frontend",
        jd=FE4_JD,
        resume=ANGULAR_CURRENT_RESUME,
        domain_fit=("same",),
        overall=(75, 100),
        checks=[
            Check("4+ years", ("met",)),
            Check("Angular", ("met",)),
            Check("RxJS", ("met",)),
            Check("Cypress", ("met",)),
        ],
        split="holdout",
    ),
    Case(
        id="t-truth-node-backed",
        about="Every skill in the skills list is shown in a dated role: no Truth Guard flags",
        jd=NODE3_JD,
        resume=NODE_BACKED_RESUME,
        domain_fit=("same",),
        overall=(75, 100),
        checks=[Check("3+ years", ("met",)), Check("Docker", ("met",))],
        split="holdout",
        flags=(),
        backed=("Node.js", "Express", "NestJS", "MongoDB", "Jest", "Docker"),
    ),
    # ------------------------------------------------------------ mobile
    Case(
        id="t-mobile-ios-swiftui-learning",
        about="UIKit developer 'currently learning SwiftUI': SwiftUI is not met",
        jd=IOS_JD,
        resume=IOS_UIKIT_RESUME,
        domain_fit=("same",),
        overall=(60, 90),
        checks=[
            Check("SwiftUI", ("partial", "missing")),
            Check("XCTest", ("met",)),
            Check("App Store", ("met",)),
            Check("4+ years", ("met",)),
            Check("Kotlin Multiplatform", ("missing",)),
        ],
        split="holdout",
    ),
    Case(
        id="t-mobile-android-fresher-projects",
        about="Projects-only fresher: skills are met through projects, 2+ years is not",
        jd=ANDROID_JD,
        resume=ANDROID_FRESHER_RESUME,
        domain_fit=("same",),
        overall=(35, 65),
        checks=[
            Check("2+ years", ("missing",)),
            Check("Kotlin", ("met",)),
            Check("Jetpack Compose", ("met",)),
            Check("Retrofit", ("met",)),
            Check("Firebase", ("met",)),
        ],
    ),
    Case(
        id="t-mobile-flutter-vs-react-native",
        about="Flutter developer against a React Native job: cross-platform equivalent, no TypeScript",
        jd=RN_JD,
        resume=FLUTTER_RESUME,
        domain_fit=("same",),
        overall=(40, 70),
        checks=[
            Check("React Native", ("equivalent", "partial")),
            Check("TypeScript", ("missing",)),
            Check("Redux", ("partial", "missing")),
            Check("Push notifications", ("met",)),
            Check("3+ years", ("partial", "met")),
        ],
        split="holdout",
    ),
    # ------------------------------------------------------------ DevOps / SRE / cloud
    Case(
        id="t-devops-k8s-tf-gha-abbrev",
        about="K8s, TF, GHA and Prom abbreviations in bullets only, no skills section",
        jd=DEVOPS2_JD,
        resume=DEVOPS_ABBREV_RESUME,
        domain_fit=("same",),
        overall=(65, 95),
        checks=[
            Check("Kubernetes", ("met", "equivalent")),
            Check("Terraform", ("met", "equivalent")),
            Check("GitHub Actions", ("met", "equivalent")),
            Check("Prometheus", ("met", "equivalent")),
            Check("Istio", ("missing",)),
        ],
        backed=("Kubernetes", "Terraform", "GitHub Actions", "Prometheus", "Grafana"),
    ),
    Case(
        id="t-sre-kubernates-typo",
        about="'Kubernates' typo everywhere: a recruiter still reads it as Kubernetes",
        jd=SRE_JD,
        resume=SRE_TYPO_RESUME,
        domain_fit=("same",),
        overall=(65, 95),
        checks=[
            Check("Kubernetes", ("met", "equivalent", "partial")),
            Check("SLO", ("met",)),
            Check("Incident", ("met",)),
            Check("4+ years", ("met",)),
            Check("Chaos", ("missing",)),
        ],
        split="holdout",
    ),
    Case(
        id="t-devops-gitlab-vs-github-actions",
        about="GitLab CI for GitHub Actions, Pulumi for Terraform, Datadog for Prometheus: equivalents",
        jd=DEVOPS2_JD,
        resume=GITLAB_RESUME,
        domain_fit=("same",),
        overall=(45, 75),
        checks=[
            Check("GitHub Actions", ("equivalent", "partial")),
            Check("Terraform", ("equivalent", "partial")),
            Check("Prometheus", ("equivalent", "partial")),
            Check("Kubernetes", ("met",)),
            Check("Istio", ("missing",)),
        ],
    ),
    Case(
        id="t-devops-azure-devops-vs-jenkins",
        about="Azure DevOps Pipelines for Jenkins and Azure Artifacts for Artifactory: equivalents",
        jd=JENKINS_JD,
        resume=AZDO_RESUME,
        domain_fit=("same",),
        overall=(55, 85),
        checks=[
            Check("Jenkins", ("equivalent", "partial")),
            Check("Artifactory", ("equivalent", "partial")),
            Check("Ansible", ("met",)),
            Check("PowerShell", ("met",)),
        ],
        split="holdout",
    ),
    Case(
        id="t-sre-familiar-terraform",
        about="'Familiar with Terraform ... never wrote modules' and 'learning Rust' must not count as met",
        jd=SRE2_JD,
        resume=OPS_FAMILIAR_RESUME,
        domain_fit=("same",),
        overall=(50, 80),
        checks=[
            Check("Terraform", ("partial", "missing")),
            Check("Prometheus", ("met",)),
            Check("on-call", ("met",)),
            Check("Python", ("met",)),
            Check("Rust", ("missing", "partial")),
        ],
    ),
    Case(
        id="t-cloud-gcp-bq-alias",
        about="GCP and BQ aliases for Google Cloud and BigQuery; company blurb and perks are noise",
        jd=GCP_JD,
        resume=GCP_RESUME,
        domain_fit=("same",),
        overall=(65, 95),
        checks=[
            Check("Google Cloud", ("met", "equivalent")),
            Check("BigQuery", ("met", "equivalent")),
            Check("Terraform", ("met",)),
            Check("Professional Cloud Architect", ("missing",)),
            Check("gym", ("not extracted",)),
            Check("carbon", ("not extracted",)),
        ],
        split="holdout",
    ),
    Case(
        id="t-cloud-aws-full-service-names",
        about="Resume spells out Elastic Compute Cloud and Simple Storage Service; CDK for CloudFormation",
        jd=AWS_JD,
        resume=AWS_FULLNAME_RESUME,
        domain_fit=("same",),
        overall=(60, 90),
        checks=[
            Check("EC2", ("met", "equivalent")),
            Check("S3", ("met", "equivalent")),
            Check("CloudFormation", ("equivalent", "partial", "met")),
            Check("RDS", ("met", "equivalent")),
            Check("3+ years", ("met",)),
            Check("SysOps", ("missing",)),
        ],
    ),
    Case(
        id="t-cloud-azure-vs-aws",
        about="Azure-only engineer against an AWS job: services map across clouds as equivalents, not met",
        jd=AWS_JD,
        resume=AZURE_RESUME,
        domain_fit=("same",),
        overall=(35, 65),
        checks=[
            Check("EC2", ("equivalent", "partial")),
            Check("CloudFormation", ("equivalent", "partial")),
            Check("RDS", ("equivalent", "partial")),
            Check("3+ years", ("partial", "missing")),
            Check("Cost", ("met", "partial")),
        ],
        split="holdout",
    ),
    Case(
        id="t-truth-aws-skills-unsupported",
        about="AWS services listed in skills but the only role is on-prem VMware: Truth Guard should flag them",
        jd=AWS_JD,
        resume=AWS_UNSUPPORTED_RESUME,
        domain_fit=("same", "adjacent"),
        overall=(25, 55),
        checks=[Check("CloudFormation", ("met", "partial")), Check("EC2", ("met", "partial"))],
        flags=("unsupported_claim",),
        backed=("VMware", "Veeam"),
    ),
    Case(
        id="t-cloudsec-cert-planned",
        about="'Preparing for the AWS Security Specialty exam' is not holding the certification",
        jd=CLOUDSEC_JD,
        resume=CLOUDSEC_RESUME,
        domain_fit=("same",),
        overall=(60, 90),
        checks=[
            Check("Specialty", ("missing", "partial")),
            Check("Wiz", ("met",)),
            Check("IAM", ("met",)),
            Check("Kubernetes", ("met", "equivalent", "partial")),
            Check("CISSP", ("missing",)),
        ],
        split="holdout",
    ),
    # ------------------------------------------------------------ data engineering / data science / ML
    Case(
        id="t-de-spark-airflow-msk",
        about="PySpark and Amazon MSK for Spark and Kafka; Redshift is only an equivalent for Snowflake",
        jd=DE_JD,
        resume=DE_AWS_RESUME,
        domain_fit=("same",),
        overall=(55, 85),
        checks=[
            Check("Spark", ("met", "equivalent")),
            Check("Airflow", ("met",)),
            Check("Kafka", ("met", "equivalent")),
            Check("Snowflake", ("equivalent", "partial")),
            Check("dbt", ("missing",)),
            Check("Delta Lake", ("missing",)),
        ],
    ),
    Case(
        id="t-de-overlapping-jobs",
        about="A part-time freelance gig overlaps the full-time job; real experience is 4.5 years, not 6.5",
        jd=DE6_JD,
        resume=DE_OVERLAP_RESUME,
        domain_fit=("same",),
        overall=(40, 70),
        checks=[
            Check("6+ years", ("partial",)),
            Check("Airflow", ("met",)),
            Check("Glue", ("met",)),
            Check("Great Expectations", ("missing",)),
            Check("Terraform", ("missing",)),
        ],
        split="holdout",
    ),
    Case(
        id="t-ds-excel-lookalike",
        about="Excel MIS reporting is not data science: no Python, scikit-learn or SQL",
        jd=DS_JD,
        resume=EXCEL_MIS_RESUME,
        domain_fit=("adjacent", "different"),
        overall=(0, 30),
        checks=[
            Check("scikit-learn", ("missing",)),
            Check("pandas", ("missing",)),
            Check("machine learning", ("missing", "partial")),
            Check("SQL", ("missing",)),
            Check("PyTorch", ("missing",)),
        ],
    ),
    Case(
        id="t-ml-pytorch-vs-tensorflow",
        about="PyTorch for TensorFlow, W&B for MLflow and Metaflow for Kubeflow: equivalents, not met",
        jd=ML_JD,
        resume=PYTORCH_RESUME,
        domain_fit=("same",),
        overall=(55, 85),
        checks=[
            Check("TensorFlow", ("equivalent", "partial")),
            Check("MLflow", ("equivalent", "partial")),
            Check("Kubeflow", ("equivalent", "partial")),
            Check("REST", ("met",)),
            Check("Feast", ("missing",)),
        ],
        split="holdout",
    ),
    Case(
        id="t-ds-fresher-projects",
        about="Statistics graduate with projects only: tools met, 1+ years of experience not met",
        jd=JR_DS_JD,
        resume=DS_FRESHER_RESUME,
        domain_fit=("same",),
        overall=(45, 75),
        checks=[
            Check("1+ years", ("missing", "partial")),
            Check("scikit-learn", ("met",)),
            Check("Seaborn", ("met",)),
            Check("SQL", ("met",)),
            Check("Degree", ("met", "equivalent")),
        ],
    ),
    Case(
        id="t-ml-llm-rag-equivalents",
        about="LlamaIndex for LangChain and pgvector/Weaviate for Pinecone: equivalents",
        jd=LLM_JD,
        resume=LLM_RESUME,
        domain_fit=("same",),
        overall=(60, 90),
        checks=[
            Check("RAG", ("met",)),
            Check("LangChain", ("equivalent", "partial")),
            Check("Pinecone", ("equivalent", "partial")),
            Check("FastAPI", ("met",)),
            Check("LoRA", ("missing",)),
        ],
        split="holdout",
    ),
    Case(
        id="t-de-azure-abbrev",
        about="ADF, ADB, ADLS and PBI abbreviations for the Azure data stack",
        jd=AZ_DE_JD,
        resume=AZ_DE_RESUME,
        domain_fit=("same",),
        overall=(70, 100),
        checks=[
            Check("Data Factory", ("met", "equivalent")),
            Check("Databricks", ("met", "equivalent")),
            Check("Data Lake", ("met", "equivalent")),
            Check("Synapse", ("met",)),
            Check("Power BI", ("met", "equivalent")),
            Check("DP-203", ("met",)),
        ],
    ),
    # ------------------------------------------------------------ QA / test automation
    Case(
        id="t-qa-selenium-java-vs-cypress-js",
        about="Selenium in Java against Cypress and JavaScript: Java is not JavaScript",
        jd=QA_JD,
        resume=SELENIUM_JAVA_RESUME,
        domain_fit=("same",),
        overall=(40, 70),
        checks=[
            Check("Cypress", ("equivalent", "partial")),
            Check("JavaScript", ("missing",)),
            Check("Postman", ("equivalent", "partial")),
            Check("Jira", ("met",)),
        ],
        split="holdout",
    ),
    Case(
        id="t-qa-manual-vs-sdet",
        about="Manual QA 'familiar with Selenium IDE' against an SDET job: automation not shown",
        jd=SDET_JD,
        resume=MANUAL_QA_RESUME,
        domain_fit=("same", "adjacent"),
        overall=(10, 40),
        checks=[
            Check("3+ years", ("missing", "partial")),
            Check("pytest", ("missing",)),
            Check("REST Assured", ("partial", "missing")),
            Check("JMeter", ("missing",)),
            Check("GitHub Actions", ("missing",)),
        ],
    ),
    Case(
        id="t-qa-gatling-vs-jmeter",
        about="Gatling for JMeter and New Relic for Dynatrace: equivalents",
        jd=PERF_JD,
        resume=GATLING_RESUME,
        domain_fit=("same",),
        overall=(55, 85),
        checks=[
            Check("JMeter", ("equivalent", "partial")),
            Check("Scala", ("met",)),
            Check("Dynatrace", ("equivalent", "partial")),
        ],
    ),
    # ------------------------------------------------------------ security
    Case(
        id="t-sec-appsec-strong",
        about="Strong AppSec match: Burp Pro alias, Semgrep/ZAP for SAST/DAST, OSCP held",
        jd=APPSEC_JD,
        resume=APPSEC_RESUME,
        domain_fit=("same",),
        overall=(75, 100),
        checks=[
            Check("OWASP", ("met",)),
            Check("Burp", ("met",)),
            Check("SAST", ("met", "equivalent")),
            Check("Threat", ("met",)),
            Check("OSCP", ("met",)),
        ],
        split="holdout",
    ),
    Case(
        id="t-sec-soc-vs-helpdesk",
        about="IT helpdesk technician against a Tier 2 SOC analyst job: adjacent, low",
        jd=SOC_JD,
        resume=HELPDESK_RESUME,
        domain_fit=("adjacent", "different"),
        overall=(0, 30),
        checks=[
            Check("Splunk", ("missing",)),
            Check("Incident response", ("missing", "partial")),
            Check("CrowdStrike", ("missing",)),
            Check("MITRE", ("missing",)),
            Check("Security+", ("missing",)),
        ],
    ),
    # ------------------------------------------------------------ embedded
    Case(
        id="t-embedded-stm32-zephyr",
        about="Zephyr for FreeRTOS, STM32L4 for Cortex-M, BLE for Bluetooth Low Energy",
        jd=EMB_JD,
        resume=STM32_RESUME,
        domain_fit=("same",),
        overall=(70, 100),
        checks=[
            Check("FreeRTOS", ("equivalent", "partial")),
            Check("Cortex", ("met", "equivalent")),
            Check("I2C", ("met",)),
            Check("Bluetooth", ("met", "equivalent")),
            Check("Embedded C", ("met",)),
        ],
        split="holdout",
    ),
    Case(
        id="t-embedded-vs-game-cpp",
        about="C++ game programmer against a firmware job: C++ is not embedded C, no RTOS or drivers",
        jd=EMB_JD,
        resume=GAME_CPP_RESUME,
        domain_fit=("adjacent", "different"),
        overall=(0, 35),
        checks=[
            Check("FreeRTOS", ("missing",)),
            Check("I2C", ("missing",)),
            Check("Cortex", ("missing",)),
            Check("Embedded C", ("partial", "missing")),
        ],
    ),
    # ------------------------------------------------------------ DBA / IT support / sysadmin
    Case(
        id="t-dba-sqlserver-vs-used-sql",
        about="A developer who 'used SQL' is not a SQL Server DBA: no backups, Always On or tuning",
        jd=MSSQL_DBA_JD,
        resume=USED_SQL_DEV_RESUME,
        domain_fit=("adjacent", "different"),
        overall=(0, 35),
        checks=[
            Check("Always On", ("missing",)),
            Check("Backup", ("missing",)),
            Check("5+ years", ("missing", "partial")),
            Check("T-SQL", ("partial", "missing")),
            Check("tuning", ("partial", "missing")),
        ],
        split="holdout",
    ),
    Case(
        id="t-dba-postgres-alias",
        about="'Postgres' for PostgreSQL; strong DBA match",
        jd=PG_DBA_JD,
        resume=PG_DBA_RESUME,
        domain_fit=("same",),
        overall=(70, 100),
        checks=[
            Check("PostgreSQL", ("met", "equivalent")),
            Check("Patroni", ("met",)),
            Check("PgBouncer", ("met",)),
            Check("4+ years", ("met",)),
            Check("RDS", ("missing",)),
        ],
    ),
    Case(
        id="t-dba-postgres-vs-oracle",
        about="Postgres DBA against an Oracle DBA job: DBA skills transfer, Oracle tooling does not",
        jd=ORA_JD,
        resume=PG_DBA_RESUME,
        domain_fit=("same",),
        overall=(25, 55),
        checks=[
            Check("Oracle", ("partial", "missing")),
            Check("Real Application", ("missing", "partial")),
            Check("RMAN", ("equivalent", "partial")),
            Check("PL/SQL", ("missing", "partial")),
        ],
        split="holdout",
    ),
    Case(
        id="t-it-support-ad-o365",
        about="AD and O365 aliases; Jira Service Management for ServiceNow; EEO text is noise",
        jd=ITSUP_JD,
        resume=ITSUP_RESUME,
        domain_fit=("same",),
        overall=(65, 95),
        checks=[
            Check("Active Directory", ("met", "equivalent")),
            Check("Microsoft 365", ("met", "equivalent")),
            Check("ServiceNow", ("equivalent", "partial")),
            Check("ITIL", ("met",)),
            Check("veterans", ("not extracted",)),
        ],
    ),
    Case(
        id="t-sysadmin-linux-career-gap",
        about="A 6.5-year career break must not count as experience: 4.3 years of Linux admin, not 11",
        jd=LINUX_JD,
        resume=LINUX_GAP_RESUME,
        domain_fit=("same",),
        overall=(55, 85),
        checks=[
            Check("5+ years", ("partial",)),
            Check("RHEL", ("met",)),
            Check("Ansible", ("met",)),
            Check("CIS", ("met",)),
        ],
        split="holdout",
    ),
    # ------------------------------------------------------------ architects / managers
    Case(
        id="t-solution-architect-associate-cert",
        about="Holds the AWS SA Associate, the job wants the Professional; pre-sales is met",
        jd=SA_JD,
        resume=SA_RESUME,
        domain_fit=("same",),
        overall=(60, 90),
        checks=[
            Check("Professional", ("partial", "missing")),
            Check("Pre-sales", ("met",)),
            Check("8+ years", ("met",)),
            Check("microservices", ("met",)),
            Check("TOGAF", ("missing",)),
        ],
    ),
    Case(
        id="t-enterprise-architect-togaf",
        about="Long senior EA resume: TOGAF, ArchiMate and capability mapping all shown",
        jd=EA_JD,
        resume=EA_RESUME,
        domain_fit=("same",),
        overall=(75, 100),
        checks=[
            Check("12+ years", ("met",)),
            Check("TOGAF", ("met",)),
            Check("ArchiMate", ("met",)),
            Check("capability", ("met",)),
            Check("executive", ("met", "partial", "equivalent")),
        ],
        split="holdout",
    ),
    Case(
        id="t-em-tech-lead-no-reports",
        about="Tech lead with 'no direct reports' against an engineering manager job",
        jd=EM_JD,
        resume=TECH_LEAD_RESUME,
        domain_fit=("same", "adjacent"),
        overall=(35, 65),
        checks=[
            Check("3+ years", ("missing", "partial")),
            Check("Performance reviews", ("missing", "partial")),
            Check("Hiring", ("partial", "met")),
            Check("Scrum", ("met",)),
            Check("backend", ("met",)),
        ],
    ),
    Case(
        id="t-em-strong-eeo-noise",
        about="Strong EM match; company values, EEO statement and benefits are noise",
        jd=EM2_JD,
        resume=EM_RESUME,
        domain_fit=("same",),
        overall=(70, 100),
        checks=[
            Check("Hiring", ("met",)),
            Check("roadmap", ("met",)),
            Check("AWS", ("met",)),
            Check("veteran", ("not extracted",)),
            Check("Parental", ("not extracted",)),
            Check("Commuter", ("not extracted",)),
        ],
        split="holdout",
    ),
    # ------------------------------------------------------------ product / design
    Case(
        id="t-pm-month-year-dates",
        about="MM/YYYY date ranges ('03/2020 – Present'): 8 years of product management",
        jd=PM_JD,
        resume=PM_RESUME,
        domain_fit=("same",),
        overall=(75, 100),
        checks=[
            Check("5+ years", ("met",)),
            Check("PRD", ("met",)),
            Check("A/B", ("met",)),
            Check("SQL", ("met",)),
            Check("SaaS", ("met",)),
        ],
    ),
    Case(
        id="t-pm-vs-backend",
        about="Product manager against a Node.js serverless backend job: wrong field",
        jd=NODE_JD,
        resume=PM_RESUME,
        domain_fit=("adjacent", "different"),
        overall=(0, 25),
        checks=[
            Check("Node.js", ("missing",)),
            Check("DynamoDB", ("missing",)),
            Check("Lambda", ("missing",)),
            Check("TypeScript", ("missing",)),
        ],
        split="holdout",
    ),
    Case(
        id="t-designer-vs-backend",
        about="Product designer against a senior Java backend job: different field, very low",
        jd=JAVA17_JD,
        resume=UX_RESUME,
        domain_fit=("different", "adjacent"),
        overall=(0, 25),
        checks=[
            Check("Java 17", ("missing",)),
            Check("Spring", ("missing",)),
            Check("PostgreSQL", ("missing",)),
            Check("Kubernetes", ("missing",)),
        ],
    ),
    Case(
        id="t-ux-designer-strong",
        about="Product designer against a senior UX job: everything shown in roles",
        jd=UX_JD,
        resume=UX_RESUME,
        domain_fit=("same",),
        overall=(75, 100),
        checks=[
            Check("Figma", ("met",)),
            Check("User research", ("met",)),
            Check("Usability", ("met",)),
            Check("design system", ("met",)),
            Check("healthcare", ("met", "partial")),
            Check("5+ years", ("met",)),
        ],
        split="holdout",
    ),
    Case(
        id="t-designer-vs-frontend",
        about="Product designer with 'HTML/CSS basics' against a React engineer job: adjacent, low",
        jd=FE_JD,
        resume=UX_RESUME,
        domain_fit=("adjacent", "different"),
        overall=(0, 30),
        checks=[
            Check("React", ("missing",)),
            Check("TypeScript", ("missing",)),
            Check("Jest", ("missing",)),
            Check("Accessibility", ("missing", "partial")),
        ],
    ),
    # ------------------------------------------------------------ Truth Guard
    Case(
        id="t-truth-devops-keyword-dump",
        about="A DevOps keyword dump with no role or project: capped at 50 and flagged no_role_evidence",
        jd=DEVOPS2_JD,
        resume=DEVOPS_DUMP,
        domain_fit=("same", "adjacent"),
        overall=(0, 50),
        flags=("no_role_evidence",),
    ),
]
