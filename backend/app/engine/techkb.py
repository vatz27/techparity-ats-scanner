"""Technology Knowledge Base: the dictionary the scan engine matches against.

Each term has aliases (other spellings of the SAME technology, counted as exact matches) and
parity links (DIFFERENT technologies that do the same job, counted as implicit matches).
Adding a term here extends scan coverage and the Tech Search page with no other change (FR-SCAN-03).

A named tool inside a broader term (Cypress in End-to-end testing, Datadog in Observability, EC2 in AWS) is its own
term, with its own parity links, and is also listed under the broader term's aliases so the broader term still counts as
met. That is the only way two terms may share a spelling: it is the earlier term's name and the later term's alias,
so a JD naming the tool gets the tool's row (_validate checks this).
A few non-technology skills that ATS filters match literally (GST returns, PPC, accountancy and lab qualifications)
live here too, under the categories their rows already had.
"""

from dataclasses import dataclass, replace

from app.engine.techkb_modern import MODERN, MODERN_FAMILIES, MODERN_IMPLIES, PEERS

LANGUAGES = "Languages"
FRONTEND = "Frontend"
BACKEND = "Backend & APIs"
CLOUD = "Cloud"
DEVOPS = "DevOps & IaC"
DATA = "Data"
ARCHITECTURE = "Architecture"
SECURITY = "Security"
QUALITY = "Testing & Observability"
ENTERPRISE = "Enterprise Platforms"
MOBILE = "Mobile"
EMBEDDED = "Embedded & IoT"
MARKETING = "Marketing"
# The same names as the requirement kinds (assess.KIND_LABEL), so these rows keep the category they had.
DOMAIN = "Domain knowledge"
CREDENTIALS = "Certifications"
LEADERSHIP = "Leadership"

CATEGORIES = [
    LANGUAGES,
    FRONTEND,
    BACKEND,
    CLOUD,
    DEVOPS,
    DATA,
    ARCHITECTURE,
    SECURITY,
    QUALITY,
    ENTERPRISE,
    MOBILE,
    EMBEDDED,
    MARKETING,
    DOMAIN,
    CREDENTIALS,
    LEADERSHIP,
]


@dataclass(frozen=True)
class Term:
    id: str
    name: str
    category: str
    aliases: tuple[str, ...] = ()
    parity: tuple[str, ...] = ()
    modern: str = ""
    description: str = ""
    # Terms that using this one always means using too (ASP.NET Core is written in C#), for per-skill years.
    implies: tuple[str, ...] = ()

    @property
    def spellings(self) -> tuple[str, ...]:
        return (self.name, *self.aliases)


def _t(id: str, name: str, category: str, *, aliases=(), parity=(), modern="", description="", implies=()) -> Term:
    return Term(id, name, category, tuple(aliases), tuple(parity), modern, description, tuple(implies))


TERMS: list[Term] = [
    # Languages
    _t("python", "Python", LANGUAGES, description="General-purpose language for backend, data and automation."),
    _t("java", "Java", LANGUAGES, aliases=["J2EE", "Java EE"], parity=["kotlin", "csharp"]),
    _t("kotlin", "Kotlin", LANGUAGES, parity=["java"]),
    _t("csharp", "C#", LANGUAGES, aliases=["C Sharp", "csharp"], parity=["java"]),
    _t("go", "Go", LANGUAGES, aliases=["Golang"], parity=["rust"]),
    _t("rust", "Rust", LANGUAGES, parity=["go", "cpp"]),
    _t("cpp", "C++", LANGUAGES, aliases=["cpp"], parity=["rust"]),
    # Single letters match only as written and never inside C#, C++, "C-suite" or "R&D" (scan.NOT_A_SHORT_NAME).
    _t("c", "C", LANGUAGES, description="Systems and embedded programming language."),
    _t("r", "R", LANGUAGES, description="Statistical computing language."),
    _t("scala", "Scala", LANGUAGES, description="JVM language for functional and data (Spark) programming."),
    _t("javascript", "JavaScript", LANGUAGES, aliases=["JS", "ES6", "ECMAScript"], parity=["typescript"]),
    _t("typescript", "TypeScript", LANGUAGES, aliases=["TS"], parity=["javascript"]),
    _t("sql", "SQL", LANGUAGES, aliases=["T-SQL", "PL/SQL"]),
    _t(
        "bash",
        "Bash",
        LANGUAGES,
        aliases=["Shell scripting"],
        parity=["powershell"],
    ),
    _t("powershell", "PowerShell", LANGUAGES, parity=["bash"]),
    # Office macros are not general-purpose programming: no parity with Python.
    _t(
        "vba",
        "VBA",
        LANGUAGES,
        aliases=["VB6", "Visual Basic"],
        modern="Python or TypeScript automation scripts",
        description="Legacy Office macro language. Recast macro work as automation engineering.",
    ),
    # Frontend
    _t("react", "React", FRONTEND, aliases=["React.js", "ReactJS"], parity=["angular", "vue", "spfx"]),
    _t("angular", "Angular", FRONTEND, parity=["react", "vue"]),
    _t(
        "angularjs",
        "AngularJS",
        FRONTEND,
        parity=["react", "angular"],
        modern="Angular or React",
        description="End-of-life since 2022. Pair it with any modern framework you have used.",
    ),
    _t("vue", "Vue", FRONTEND, aliases=["Vue.js", "VueJS"], parity=["react", "angular"]),
    _t("nextjs", "Next.js", FRONTEND, aliases=["NextJS"], parity=["react"]),
    _t("jquery", "jQuery", FRONTEND, parity=["react"], modern="React or plain modern JavaScript"),
    _t(
        "microfrontends", "Micro-frontends", FRONTEND, aliases=["Micro frontends", "Module Federation"], parity=["spfx"]
    ),
    _t("tailwind", "Tailwind CSS", FRONTEND, aliases=["Tailwind"]),
    _t("storybook", "Storybook", FRONTEND, description="Component workshop for building and documenting UI."),
    _t(
        "wpf",
        "WPF",
        FRONTEND,
        aliases=["WinForms", "Windows Forms"],
        parity=["react"],
        modern="React or another component-based UI framework",
        description="Desktop UI. Describe it as component-based UI engineering with data binding.",
    ),
    # Mobile
    _t("android", "Android", MOBILE, parity=["ios"]),
    _t("ios", "iOS", MOBILE, parity=["android"]),
    _t("reactnative", "React Native", MOBILE, parity=["flutter", "react"]),
    _t("flutter", "Flutter", MOBILE, parity=["reactnative"]),
    _t("jetpackcompose", "Jetpack Compose", MOBILE, parity=["swiftui"]),
    _t("swiftui", "SwiftUI", MOBILE, parity=["jetpackcompose"]),
    # Backend & APIs
    _t("rest", "REST APIs", BACKEND, aliases=["REST", "RESTful", "REST API", "Web API"], parity=["graphql", "grpc"]),
    _t("graphql", "GraphQL", BACKEND, parity=["rest"]),
    _t("grpc", "gRPC", BACKEND, aliases=["Protocol Buffers", "protobuf"], parity=["rest"]),
    _t("nodejs", "Node.js", BACKEND, aliases=["NodeJS", "Express.js"], parity=["dotnet", "spring"]),
    _t(
        "dotnet",
        ".NET",
        BACKEND,
        aliases=[".NET Core", "ASP.NET", "ASP.NET Core", "dotnet"],
        parity=["spring", "nodejs"],
        implies=["csharp"],
    ),
    _t("spring", "Spring Boot", BACKEND, aliases=["Spring"], parity=["dotnet", "nodejs"]),
    _t("django", "Django", BACKEND, parity=["fastapi", "flask"]),
    _t("fastapi", "FastAPI", BACKEND, parity=["flask", "django"]),
    _t("flask", "Flask", BACKEND, parity=["fastapi", "django"]),
    _t(
        "wcf",
        "WCF",
        BACKEND,
        aliases=["SOAP", "ASMX"],
        parity=["rest", "grpc"],
        modern="REST or gRPC services",
        description="Legacy SOAP services. Lead with the API design, versioning and contracts you owned.",
    ),
    _t("firebase", "Firebase", BACKEND, aliases=["Firestore"], parity=["supabase"]),
    _t("supabase", "Supabase", BACKEND, parity=["firebase"]),
    _t("tokio", "Tokio", BACKEND, description="Asynchronous runtime for Rust."),
    _t(
        "kafka",
        "Kafka",
        BACKEND,
        aliases=["Apache Kafka", "Amazon MSK", "Confluent Cloud", "Confluent Platform"],
        parity=["rabbitmq", "eventhubs", "sqs"],
    ),
    _t("rabbitmq", "RabbitMQ", BACKEND, parity=["kafka", "sqs"]),
    _t("sqs", "Amazon SQS", BACKEND, aliases=["SQS", "SNS"], parity=["kafka", "rabbitmq"]),
    _t(
        "eventhubs",
        "Azure Event Hubs",
        BACKEND,
        aliases=["Event Hubs", "Azure Service Bus", "Service Bus"],
        parity=["kafka"],
    ),
    _t(
        "biztalk",
        "BizTalk",
        BACKEND,
        aliases=["BizTalk Server"],
        parity=["kafka", "logicapps"],
        modern="Event-driven integration (Kafka, Logic Apps)",
        description="Legacy integration broker. Frame it as enterprise integration and event routing.",
    ),
    # Cloud. EC2 and S3 come before AWS, which lists them as aliases too.
    _t(
        "ec2",
        "EC2",
        CLOUD,
        aliases=["Amazon EC2", "Elastic Compute Cloud"],
        parity=["azurevm", "gce"],
    ),
    _t(
        "s3",
        "S3",
        CLOUD,
        aliases=["Amazon S3", "Simple Storage Service"],
        parity=["azureblob", "gcs"],
    ),
    _t(
        "azurevm",
        "Azure VMs",
        CLOUD,
        aliases=["Azure Virtual Machines"],
        parity=["ec2", "gce"],
    ),
    _t("gce", "Compute Engine", CLOUD, aliases=["Google Compute Engine"], parity=["ec2", "azurevm"]),
    _t("azureblob", "Azure Blob Storage", CLOUD, aliases=["Azure Blob"], parity=["s3", "gcs"]),
    _t("gcs", "Google Cloud Storage", CLOUD, parity=["s3", "azureblob"]),
    _t("aws", "AWS", CLOUD, aliases=["Amazon Web Services", "EC2", "S3", "Lambda"], parity=["azure", "gcp"]),
    _t("azure", "Azure", CLOUD, aliases=["Microsoft Azure"], parity=["aws", "gcp"]),
    _t("gcp", "GCP", CLOUD, aliases=["Google Cloud", "Google Cloud Platform"], parity=["aws", "azure"]),
    _t("serverless", "Serverless", CLOUD, aliases=["Azure Functions", "Cloud Functions", "Cloud Run"], parity=["aws"]),
    _t(
        "onprem",
        "On-premises infrastructure",
        CLOUD,
        aliases=["On-prem", "On-premise", "Data center"],
        modern="Cloud migration (AWS, Azure or GCP)",
        description="Name any migration or hybrid work: it reads as cloud experience.",
    ),
    # DevOps & IaC
    _t("kubernetes", "Kubernetes", DEVOPS, aliases=["K8s", "EKS", "AKS", "GKE"], parity=["openshift"]),
    _t("openshift", "OpenShift", DEVOPS, parity=["kubernetes"]),
    _t("docker", "Docker", DEVOPS, aliases=["Containers", "Containerization", "Podman"]),
    _t(
        "terraform",
        "Terraform",
        DEVOPS,
        aliases=[
            "IaC",
            "Infrastructure as Code",
            "OpenTofu",
            "TF modules",
        ],
        parity=["arm", "cloudformation", "pulumi", "serverlessframework"],
    ),
    _t("arm", "ARM templates", DEVOPS, aliases=["Bicep", "ARM template"], parity=["terraform"]),
    _t(
        "cloudformation",
        "CloudFormation",
        DEVOPS,
        aliases=["AWS CDK", "CDK"],
        parity=["terraform", "serverlessframework"],
    ),
    _t(
        "serverlessframework",
        "Serverless Framework",
        DEVOPS,
        parity=["cloudformation", "terraform"],
    ),
    _t("pulumi", "Pulumi", DEVOPS, parity=["terraform"]),
    _t("ansible", "Ansible", DEVOPS, aliases=["Chef", "Puppet"], parity=["terraform"]),
    _t(
        "cicd",
        "CI/CD",
        DEVOPS,
        aliases=["CI / CD", "Continuous Integration", "Continuous Delivery", "Continuous Deployment"],
        parity=["jenkins", "githubactions", "azuredevops", "gitlabci"],
    ),
    # CI servers: any one stands in for another.
    _t("jenkins", "Jenkins", DEVOPS, parity=["cicd", "githubactions", "gitlabci", "azuredevops"]),
    _t("githubactions", "GitHub Actions", DEVOPS, aliases=["GHA"], parity=["cicd", "jenkins", "gitlabci"]),
    _t("gitlabci", "GitLab CI", DEVOPS, parity=["cicd", "githubactions", "jenkins"]),
    _t(
        "azuredevops",
        "Azure DevOps",
        DEVOPS,
        aliases=["Azure Pipelines", "TFS", "VSTS"],
        parity=["cicd", "githubactions", "jenkins", "gitlabci"],
    ),
    _t(
        "artifactory",
        "Artifactory",
        DEVOPS,
        aliases=["JFrog Artifactory", "JFrog"],
        parity=["azureartifacts", "nexus"],
    ),
    _t("azureartifacts", "Azure Artifacts", DEVOPS, parity=["artifactory", "nexus"]),
    _t("nexus", "Nexus Repository", DEVOPS, aliases=["Sonatype Nexus"], parity=["artifactory", "azureartifacts"]),
    _t(
        "buildscripts",
        "Build scripts",
        DEVOPS,
        aliases=["Automated build scripts", "MSBuild", "Batch scripts"],
        parity=["cicd"],
        modern="CI/CD pipeline automation",
        description="Say CI/CD pipeline automation if your scripts built, tested or deployed on every change.",
    ),
    _t("gitops", "GitOps", DEVOPS, aliases=["Argo CD", "ArgoCD", "Flux"], parity=["cicd"]),
    # Data
    _t("postgresql", "PostgreSQL", DATA, aliases=["Postgres"], parity=["mysql", "sqlserver", "oracle"]),
    # Managed relational databases. Azure SQL is also listed under SQL Server, the engine it runs.
    _t(
        "rds",
        "RDS",
        DATA,
        aliases=[
            "Amazon RDS",
            "Relational Database Service",
            "Amazon Aurora",
            "AWS Aurora",
            "Aurora PostgreSQL",
            "Aurora MySQL",
        ],
        parity=["azuresql", "cloudsql"],
    ),
    _t(
        "azuresql",
        "Azure SQL",
        DATA,
        parity=["rds", "cloudsql"],
    ),
    _t("cloudsql", "Cloud SQL", DATA, parity=["rds", "azuresql"]),
    _t("mysql", "MySQL", DATA, aliases=["MariaDB"], parity=["postgresql", "sqlserver"]),
    _t(
        "sqlserver",
        "SQL Server",
        DATA,
        aliases=["MSSQL", "Microsoft SQL Server", "Azure SQL"],
        parity=["postgresql", "mysql"],
    ),
    _t("oracle", "Oracle Database", DATA, aliases=["Oracle DB"], parity=["postgresql", "sqlserver"]),
    _t(
        "efcore",
        "Entity Framework Core",
        DATA,
        aliases=["Entity Framework", "EF Core", "EF6"],
        description=".NET's object-relational mapper for data access.",
    ),
    _t("mongodb", "MongoDB", DATA, aliases=["Mongo"], parity=["dynamodb", "cosmosdb"]),
    _t(
        "dynamodb",
        "DynamoDB",
        DATA,
        aliases=["Amazon DynamoDB", "Dynamo"],
        parity=["mongodb", "cosmosdb"],
    ),
    _t("cosmosdb", "Cosmos DB", DATA, aliases=["CosmosDB", "Azure Cosmos DB"], parity=["mongodb", "dynamodb"]),
    _t("redis", "Redis", DATA, aliases=["Memcached", "ElastiCache"]),
    _t("elasticsearch", "Elasticsearch", DATA, aliases=["Elastic", "OpenSearch"]),
    _t("spark", "Apache Spark", DATA, aliases=["Spark", "PySpark", "Databricks"], parity=["snowflake"]),
    # Cloud data warehouses: different products that do the same job.
    _t("snowflake", "Snowflake", DATA, parity=["spark", "redshift", "bigquery", "synapse"]),
    _t("redshift", "Redshift", DATA, aliases=["Amazon Redshift"], parity=["bigquery", "synapse"]),
    _t("bigquery", "BigQuery", DATA, aliases=["BQ"], parity=["redshift", "synapse"]),
    _t(
        "synapse",
        "Azure Synapse",
        DATA,
        aliases=["Synapse"],
        parity=["redshift", "bigquery"],
    ),
    # BI tools. Power BI comes before Power Platform, which lists it as an alias too.
    _t("powerbi", "Power BI", DATA, aliases=["PBI", "Microsoft Power BI"], parity=["tableau", "qlik"]),
    _t("tableau", "Tableau", DATA, parity=["powerbi", "qlik"]),
    _t("qlik", "Qlik", DATA, aliases=["QlikView"], parity=["powerbi", "tableau"]),
    _t("dbt", "dbt", DATA, description="SQL-based data transformation (data build tool)."),
    _t("pandas", "pandas", DATA, parity=["polars"]),
    _t("polars", "Polars", DATA, parity=["pandas"]),
    _t(
        "abtesting",
        "A/B testing",
        DATA,
        aliases=[
            "A/B test",
            "A/B experiments",
            "AB testing",
            "Split testing",
            "split test",
            "split tests",
            "Multivariate testing",
        ],
    ),
    _t(
        "ssis",
        "SSIS",
        DATA,
        aliases=["SQL Server Integration Services", "Informatica"],
        parity=["airflow", "spark", "adf"],
        modern="Modern data pipelines (Airflow, Spark)",
    ),
    _t("airflow", "Airflow", DATA, aliases=["Apache Airflow", "Dagster"], parity=["ssis", "adf"]),
    _t("adf", "Azure Data Factory", DATA, aliases=["ADF", "Data Factory"], parity=["airflow", "ssis"]),
    _t("kubeflow", "Kubeflow", DATA, parity=["metaflow"]),
    _t("metaflow", "Metaflow", DATA, parity=["kubeflow"]),
    _t("langchain", "LangChain", DATA, parity=["llamaindex"]),
    _t("llamaindex", "LlamaIndex", DATA, aliases=["Llama Index", "GPT Index"], parity=["langchain"]),
    # Database backup tools: each is tied to its own database engine.
    _t("pgbackrest", "pgBackRest", DATA, parity=["rman"]),
    _t("rman", "RMAN", DATA, aliases=["Oracle Recovery Manager"], parity=["pgbackrest"]),
    _t(
        "machinelearning",
        "Machine learning",
        DATA,
        aliases=["ML", "Deep learning", "PyTorch", "TensorFlow", "scikit-learn"],
    ),
    _t(
        "llm",
        "LLMs",
        DATA,
        aliases=["LLM", "Large language models", "Generative AI", "GenAI", "RAG"],
        parity=["machinelearning"],
    ),
    # Architecture
    _t(
        "microservices",
        "Microservices",
        ARCHITECTURE,
        aliases=["Micro-services", "Microservice", "Service-oriented architecture", "SOA"],
        parity=["eventdriven", "rest"],
    ),
    _t(
        "eventdriven",
        "Event-driven architecture",
        ARCHITECTURE,
        aliases=["Event-driven", "Event sourcing", "CQRS", "Pub/Sub"],
        parity=["kafka", "microservices"],
    ),
    _t(
        "cloudarchitecture",
        "Cloud architecture",
        ARCHITECTURE,
        aliases=["Cloud-native", "Cloud native", "Solution architecture", "Solutions architecture"],
        parity=["aws", "azure", "gcp"],
    ),
    _t(
        "systemdesign",
        "System design",
        ARCHITECTURE,
        aliases=["Distributed systems", "High availability", "Scalability"],
    ),
    _t("ddd", "Domain-driven design", ARCHITECTURE, aliases=["DDD", "Bounded contexts"]),
    _t(
        "lowcode",
        "Low-code modernization",
        ARCHITECTURE,
        aliases=["Low-code", "Low code", "No-code"],
        parity=["powerplatform", "sharepoint"],
    ),
    _t(
        "monolith",
        "Monolith",
        ARCHITECTURE,
        aliases=["Monolithic application", "N-tier"],
        parity=["microservices"],
        modern="Microservices or modular architecture",
        description="If you split or modernised a monolith, say so: that is microservices experience.",
    ),
    # Security. Active Directory comes before SSO, which lists it as an alias too.
    _t(
        "activedirectory",
        "Active Directory",
        SECURITY,
        aliases=["AD", "Microsoft Active Directory"],
        parity=["ldap"],
    ),
    _t("ldap", "LDAP", SECURITY, aliases=["OpenLDAP"], parity=["activedirectory"]),
    _t("oauth", "OAuth 2.0", SECURITY, aliases=["OAuth", "OAuth2", "OpenID Connect", "OIDC", "JWT"], parity=["sso"]),
    _t(
        "sso",
        "SSO",
        SECURITY,
        aliases=["Single sign-on", "SAML", "Azure AD", "Entra ID", "Okta", "Active Directory"],
        parity=["oauth"],
    ),
    _t("zerotrust", "Zero trust", SECURITY, aliases=["Zero-trust"]),
    _t("owasp", "OWASP", SECURITY, aliases=["OWASP Top 10", "Application security", "AppSec", "Threat modeling"]),
    _t(
        "burpsuite",
        "Burp Suite",
        SECURITY,
        aliases=["Burp"],
        parity=["owaspzap"],
    ),
    _t("owaspzap", "OWASP ZAP", SECURITY, aliases=["ZAP", "Zed Attack Proxy"], parity=["burpsuite"]),
    _t("compliance", "Compliance", SECURITY, aliases=["SOC 2", "SOC2", "ISO 27001", "GDPR", "HIPAA", "PCI DSS"]),
    # Testing & Observability. Named tools come before the practice that lists them as aliases.
    _t("cypress", "Cypress", QUALITY, parity=["playwright", "selenium"]),
    _t("playwright", "Playwright", QUALITY, parity=["cypress", "selenium"]),
    _t("selenium", "Selenium", QUALITY, parity=["cypress", "playwright"]),
    _t("postman", "Postman", QUALITY, parity=["soapui"]),
    _t("soapui", "SoapUI", QUALITY, aliases=["ReadyAPI"], parity=["postman"]),
    _t("restassured", "REST Assured", QUALITY, aliases=["RestAssured"]),
    # Load testing tools: any one stands in for another.
    _t("jmeter", "JMeter", QUALITY, aliases=["Apache JMeter"], parity=["gatling", "k6", "locust", "loadrunner"]),
    _t("gatling", "Gatling", QUALITY, parity=["jmeter", "k6", "locust", "loadrunner"]),
    _t("k6", "k6", QUALITY, parity=["jmeter", "gatling", "locust", "loadrunner"]),
    _t("locust", "Locust", QUALITY, parity=["jmeter", "gatling", "k6", "loadrunner"]),
    _t("loadrunner", "LoadRunner", QUALITY, parity=["jmeter", "gatling", "k6"]),
    # Monitoring tools. APM suites stand in for each other; Prometheus and Grafana are compared with the
    # suites that cover their job (metrics, dashboards), not with each other.
    _t("prometheus", "Prometheus", QUALITY, aliases=["Prom", "PromQL", "Alertmanager"], parity=["datadog", "newrelic"]),
    _t("grafana", "Grafana", QUALITY, parity=["datadog", "newrelic", "kibana"]),
    _t("kibana", "Kibana", QUALITY, parity=["grafana"]),
    _t("datadog", "Datadog", QUALITY, parity=["newrelic", "dynatrace", "appdynamics", "prometheus", "grafana"]),
    _t("newrelic", "New Relic", QUALITY, parity=["datadog", "dynatrace", "appdynamics", "prometheus", "grafana"]),
    _t("dynatrace", "Dynatrace", QUALITY, parity=["datadog", "newrelic", "appdynamics"]),
    _t("appdynamics", "AppDynamics", QUALITY, aliases=["AppD"], parity=["datadog", "newrelic", "dynatrace"]),
    _t("splunk", "Splunk", QUALITY, parity=["elasticsearch"]),
    _t(
        "unittesting",
        "Automated testing",
        QUALITY,
        aliases=[
            "Unit testing",
            "Unit tests",
            "TDD",
            "Jest",
            "pytest",
            "JUnit",
            "xUnit",
            "NUnit",
            "Integration testing",
        ],
    ),
    _t("e2etesting", "End-to-end testing", QUALITY, aliases=["E2E testing", "Playwright", "Cypress", "Selenium"]),
    _t(
        "observability",
        "Observability",
        QUALITY,
        aliases=[
            "Monitoring",
            "Prometheus",
            "Grafana",
            "Datadog",
            "OpenTelemetry",
            "New Relic",
            "Dynatrace",
            "AppDynamics",
            "Splunk",
            "Application Insights",
        ],
    ),
    _t(
        "sre",
        "SRE",
        QUALITY,
        aliases=["Site reliability engineering", "SLO", "SLOs", "SLA", "Incident management", "On-call"],
    ),
    # Enterprise platforms (the legacy stacks this product translates)
    _t(
        "sharepoint",
        "SharePoint",
        ENTERPRISE,
        aliases=["SharePoint Online", "SharePoint SE", "SharePoint Server"],
        parity=["lowcode", "powerplatform"],
        modern="Enterprise content platforms and low-code modernization",
        description="Lead with the business process, scale and integrations, not just the product name.",
    ),
    _t(
        "spfx",
        "SharePoint SPFx",
        ENTERPRISE,
        aliases=["SPFx", "SharePoint Framework"],
        parity=["react", "microfrontends"],
        modern="React micro-frontends with TypeScript",
        description='Do not list SPFx alone. Say "React-based component framework, TypeScript, REST API integration".',
    ),
    _t(
        "powerplatform",
        "Power Platform",
        ENTERPRISE,
        aliases=["Power Apps", "PowerApps", "Power Automate", "Power BI", "Dataverse"],
        parity=["lowcode", "sharepoint"],
        modern="Low-code modernization and process automation",
    ),
    _t("logicapps", "Logic Apps", ENTERPRISE, aliases=["Azure Logic Apps"], parity=["powerplatform", "eventdriven"]),
    _t("dynamics", "Dynamics 365", ENTERPRISE, aliases=["Dynamics CRM", "Microsoft Dynamics"], parity=["salesforce"]),
    _t("salesforce", "Salesforce", ENTERPRISE, aliases=["Apex", "Salesforce CRM"], parity=["dynamics"]),
    _t("sap", "SAP", ENTERPRISE, aliases=["SAP S/4HANA", "ABAP"]),
    _t("servicenow", "ServiceNow", ENTERPRISE, parity=["jsm", "bmcremedy"]),
    _t(
        "jsm",
        "Jira Service Management",
        ENTERPRISE,
        aliases=["JSM", "Jira Service Desk"],
        parity=["servicenow", "bmcremedy"],
    ),
    _t("bmcremedy", "BMC Remedy", ENTERPRISE, aliases=["BMC Helix", "Remedy ITSM"], parity=["servicenow", "jsm"]),
    _t("zendesk", "Zendesk", ENTERPRISE, parity=["freshdesk", "zohodesk"]),
    _t("freshdesk", "Freshdesk", ENTERPRISE, parity=["zendesk", "zohodesk"]),
    _t("zohodesk", "Zoho Desk", ENTERPRISE, parity=["zendesk", "freshdesk"]),
    # Procurement suites. Ariba is written "SAP Ariba", which would otherwise read as SAP alone.
    _t("ariba", "SAP Ariba", ENTERPRISE, aliases=["Ariba"], parity=["coupa"], implies=["sap"]),
    _t("coupa", "Coupa", ENTERPRISE, parity=["ariba"]),
    _t("sapfico", "SAP FICO", ENTERPRISE, aliases=["FICO", "SAP FI/CO", "SAP FI", "FI/CO"], implies=["sap"]),
    # Embedded & IoT
    _t(
        "armcortex",
        "ARM Cortex",
        EMBEDDED,
        aliases=[
            "Cortex-M",
            "Cortex-M0",
            "Cortex-M0+",
            "Cortex-M3",
            "Cortex-M4",
            "Cortex-M7",
            "Cortex-M33",
            "Cortex-A",
            "ARM microcontrollers",
        ],
    ),
    _t("freertos", "FreeRTOS", EMBEDDED, aliases=["Free RTOS"], parity=["zephyr"]),
    _t("zephyr", "Zephyr RTOS", EMBEDDED, aliases=["Zephyr"], parity=["freertos"]),
    _t("ble", "Bluetooth Low Energy", EMBEDDED, aliases=["BLE", "Bluetooth LE", "Bluetooth Smart"]),
    # Marketing. Paid search on any ad platform is PPC.
    _t(
        "ppc",
        "PPC",
        MARKETING,
        aliases=[
            "Pay-per-click",
            "Paid search",
            "Google Ads",
            "Google AdWords",
            "AdWords",
            "Microsoft Advertising",
            "Bing Ads",
        ],
    ),
    _t("googleanalytics", "Google Analytics", MARKETING, aliases=["GA4", "Universal Analytics"]),
    # Domain knowledge an ATS matches literally. GSTR-1, GSTR-3B... are the GST returns themselves.
    _t(
        "gst",
        "GST",
        DOMAIN,
        aliases=["GSTR-1", "GSTR-3B", "GSTR-9", "GSTR-2A", "GSTR-2B"],
    ),
    _t("bbs", "BBS", DOMAIN, aliases=["Bar bending schedule", "Bar bending schedules"]),
    # Laboratory quality control: Levey-Jennings charts are how IQC results are plotted and judged, so recording IQC
    # is related evidence, not the charts themselves.
    _t(
        "leveyjennings",
        "Levey-Jennings charts",
        DOMAIN,
        aliases=["Levey-Jennings", "Levey Jennings", "Westgard rules"],
        parity=["iqc"],
    ),
    _t("iqc", "IQC", DOMAIN, aliases=["Internal quality control"], parity=["leveyjennings"]),
    # Qualifications. A JD's "CPA or ACCA" accepts either; DMLT and a B.Sc. in MLT are related, not the same.
    _t("cpa", "CPA", CREDENTIALS, aliases=["Certified Public Accountant"], parity=["acca"]),
    _t("acca", "ACCA", CREDENTIALS, aliases=["FCCA", "Chartered Certified Accountant"], parity=["cpa"]),
    _t(
        "dmlt",
        "DMLT",
        CREDENTIALS,
        aliases=["Diploma in Medical Laboratory Technology", "Diploma in Medical Lab Technology"],
        parity=["bscmlt"],
    ),
    _t(
        "bscmlt",
        "B.Sc. MLT",
        CREDENTIALS,
        aliases=[
            "B.Sc. Medical Laboratory Technology",
            "Bachelor of Medical Laboratory Technology",
            "BMLT",
        ],
        parity=["dmlt"],
    ),
    # Leadership (seniority and scope)
    _t(
        "mentoring", "Mentoring", LEADERSHIP, aliases=["Mentored", "Mentor", "Coached", "Coaching"], parity=["teamlead"]
    ),
    _t(
        "teamlead",
        "Team leadership",
        LEADERSHIP,
        aliases=[
            "Led a team",
            "Team lead",
            "Tech lead",
            "Technical lead",
            "Engineering manager",
            "Managed a team",
            "Led teams",
        ],
    ),
    _t(
        "stakeholders",
        "Stakeholder management",
        LEADERSHIP,
        aliases=["Stakeholders", "Cross-functional", "C-level stakeholders"],
    ),
    _t("agile", "Agile", LEADERSHIP, aliases=["Scrum", "Kanban", "SAFe", "Sprint planning", "Sprints"]),
    _t(
        "budget",
        "Budget ownership",
        LEADERSHIP,
        aliases=["Budget", "P&L", "Cost optimization", "Cost optimisation", "FinOps"],
    ),
    _t(
        "roadmap", "Technical roadmap", LEADERSHIP, aliases=["Roadmap", "Technical strategy", "Architecture governance"]
    ),
]


def _with_modern(term: Term) -> Term:
    """A term with the peers and implied terms techkb_modern adds to it."""
    peers = [other for group in PEERS if term.id in group for other in group if other != term.id]
    return replace(
        term,
        parity=tuple(dict.fromkeys([*term.parity, *peers])),
        implies=tuple(dict.fromkeys([*term.implies, *MODERN_IMPLIES.get(term.id, ())])),
    )


# The modern rows come first: a tool's own row ("RAG") must precede the broader term that lists it as an alias.
TERMS = [_with_modern(t) for t in [*(Term(*row) for row in MODERN), *TERMS]]
TERMS_BY_ID: dict[str, Term] = {term.id: term for term in TERMS}

# Practices and categories whose parity links are instances of them (Jenkins is CI/CD, AWS is a cloud platform):
# still equivalent for scoring, but "Jenkins (comparable to CI/CD)" is not a rewording Parity Bridge offers.
UMBRELLAS = {"cicd", "cloudarchitecture", "eventdriven", "lowcode"}
# Alternatives in one family: React and Angular do the same job, but knowing one is not knowing the other. The semantic
# engine counts one for the other as partial, never equivalent, so Parity Bridge doesn't reword them either.
FAMILIES = [
    frozenset({"react", "angular", "angularjs", "vue"}),
    frozenset({"dotnet", "spring", "nodejs"}),
    frozenset({"django", "fastapi", "flask"}),
    # Relational databases: SQL carries over, but administering or tuning one engine is not knowing another.
    frozenset({"postgresql", "mysql", "sqlserver", "oracle"}),
    # API styles: REST experience is not GraphQL experience.
    frozenset({"rest", "graphql", "grpc"}),
    frozenset({"reactnative", "flutter"}),
    frozenset({"reactnative", "react"}),
    frozenset({"android", "ios"}),
    frozenset({"jetpackcompose", "swiftui"}),
    frozenset({"leveyjennings", "iqc"}),
    *MODERN_FAMILIES,
]


def implied(term_ids: set[str]) -> set[str]:
    """The terms plus every term they imply, transitively: {"sapfico"} -> {"sapfico", "sap"}."""
    found, todo = set(term_ids), list(term_ids)
    while todo:
        for other in TERMS_BY_ID[todo.pop()].implies:
            if other not in found:
                found.add(other)
                todo.append(other)
    return found


def same_family(a: str, b: str) -> bool:
    return any(a in family and b in family for family in FAMILIES)


def _validate() -> None:
    ids = [term.id for term in TERMS]
    duplicates = {i for i in ids if ids.count(i) > 1}
    if duplicates:
        raise ValueError(f"Duplicate Tech KB ids: {sorted(duplicates)}")
    for term in TERMS:
        unknown = [p for p in (*term.parity, *term.implies) if p not in TERMS_BY_ID]
        if unknown:
            raise ValueError(f"{term.id} has unknown parity or implies ids: {unknown}")
        if term.category not in CATEGORIES:
            raise ValueError(f"{term.id} has unknown category {term.category}")
    if UMBRELLAS - TERMS_BY_ID.keys():
        raise ValueError(f"Unknown umbrella ids: {sorted(UMBRELLAS - TERMS_BY_ID.keys())}")
    unknown_family = set().union(*FAMILIES) - TERMS_BY_ID.keys()
    if unknown_family:
        raise ValueError(f"Unknown family ids: {sorted(unknown_family)}")
    _validate_shared_spellings()


def _validate_shared_spellings() -> None:
    """A spelling in two terms must be the earlier term's name and an alias of the later one (Cypress, then End-to-end
    testing). The scan keeps one row per spelling, the first term's, so the named tool gets its own row."""
    first: dict[str, Term] = {}
    for term in TERMS:
        for spelling in term.spellings:
            earlier = first.setdefault(spelling.lower(), term)
            if earlier is not term and (spelling.lower() != earlier.name.lower() or spelling not in term.aliases):
                raise ValueError(
                    f"{spelling!r} is in {earlier.id} and {term.id}; only a name may reappear, as an alias"
                )


_validate()


def search(query: str = "", category: str | None = None) -> list[Term]:
    q = query.strip().lower()
    results = []
    for term in TERMS:
        if category and term.category != category:
            continue
        haystack = " ".join((*term.spellings, term.category, term.modern)).lower()
        if not q or q in haystack:
            results.append(term)
    return results
