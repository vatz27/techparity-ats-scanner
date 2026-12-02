"""Technology Knowledge Base: the dictionary the scan engine matches against.

Each term has aliases (other spellings of the SAME technology, counted as exact matches) and
parity links (DIFFERENT technologies that do the same job, counted as implicit matches).
Adding a term here extends scan coverage and the Tech Search page with no other change (FR-SCAN-03).
"""

from dataclasses import dataclass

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

    @property
    def spellings(self) -> tuple[str, ...]:
        return (self.name, *self.aliases)


def _t(id: str, name: str, category: str, *, aliases=(), parity=(), modern="", description="") -> Term:
    return Term(id, name, category, tuple(aliases), tuple(parity), modern, description)


TERMS: list[Term] = [
    # Languages
    _t("python", "Python", LANGUAGES, description="General-purpose language for backend, data and automation."),
    _t("java", "Java", LANGUAGES, aliases=["J2EE", "Java EE"], parity=["kotlin", "csharp"]),
    _t("kotlin", "Kotlin", LANGUAGES, parity=["java"]),
    _t("csharp", "C#", LANGUAGES, aliases=["C Sharp", "csharp"], parity=["java"]),
    _t("go", "Go", LANGUAGES, aliases=["Golang"], parity=["rust"]),
    _t("rust", "Rust", LANGUAGES, parity=["go", "cpp"]),
    _t("cpp", "C++", LANGUAGES, aliases=["cpp"], parity=["rust"]),
    _t("javascript", "JavaScript", LANGUAGES, aliases=["JS", "ES6", "ECMAScript"], parity=["typescript"]),
    _t("typescript", "TypeScript", LANGUAGES, aliases=["TS"], parity=["javascript"]),
    _t("sql", "SQL", LANGUAGES, aliases=["T-SQL", "PL/SQL"]),
    _t(
        "vba",
        "VBA",
        LANGUAGES,
        aliases=["VB6", "Visual Basic"],
        parity=["python"],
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
    _t(
        "wpf",
        "WPF",
        FRONTEND,
        aliases=["WinForms", "Windows Forms"],
        parity=["react"],
        modern="React or another component-based UI framework",
        description="Desktop UI. Describe it as component-based UI engineering with data binding.",
    ),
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
    _t("kafka", "Kafka", BACKEND, aliases=["Apache Kafka"], parity=["rabbitmq", "eventhubs", "sqs"]),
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
    # Cloud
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
        aliases=["IaC", "Infrastructure as Code", "OpenTofu"],
        parity=["arm", "cloudformation", "pulumi"],
    ),
    _t("arm", "ARM templates", DEVOPS, aliases=["Bicep", "ARM template"], parity=["terraform"]),
    _t("cloudformation", "CloudFormation", DEVOPS, aliases=["AWS CDK", "CDK"], parity=["terraform"]),
    _t("pulumi", "Pulumi", DEVOPS, parity=["terraform"]),
    _t("ansible", "Ansible", DEVOPS, aliases=["Chef", "Puppet"], parity=["terraform"]),
    _t(
        "cicd",
        "CI/CD",
        DEVOPS,
        aliases=["CI / CD", "Continuous Integration", "Continuous Delivery", "Continuous Deployment"],
        parity=["jenkins", "githubactions", "azuredevops", "gitlabci"],
    ),
    _t("jenkins", "Jenkins", DEVOPS, parity=["cicd", "githubactions"]),
    _t("githubactions", "GitHub Actions", DEVOPS, parity=["cicd", "jenkins"]),
    _t("gitlabci", "GitLab CI", DEVOPS, parity=["cicd", "githubactions"]),
    _t(
        "azuredevops",
        "Azure DevOps",
        DEVOPS,
        aliases=["Azure Pipelines", "TFS", "VSTS"],
        parity=["cicd", "githubactions"],
    ),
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
    _t("dynamodb", "DynamoDB", DATA, parity=["mongodb", "cosmosdb"]),
    _t("cosmosdb", "Cosmos DB", DATA, aliases=["CosmosDB", "Azure Cosmos DB"], parity=["mongodb", "dynamodb"]),
    _t("redis", "Redis", DATA, aliases=["Memcached", "ElastiCache"]),
    _t("elasticsearch", "Elasticsearch", DATA, aliases=["Elastic", "OpenSearch"]),
    _t("spark", "Apache Spark", DATA, aliases=["Spark", "PySpark", "Databricks"], parity=["snowflake"]),
    _t("snowflake", "Snowflake", DATA, aliases=["BigQuery", "Redshift", "Synapse"], parity=["spark"]),
    _t(
        "ssis",
        "SSIS",
        DATA,
        aliases=["SQL Server Integration Services", "Informatica"],
        parity=["airflow", "spark"],
        modern="Modern data pipelines (Airflow, Spark)",
    ),
    _t("airflow", "Airflow", DATA, aliases=["Apache Airflow", "Azure Data Factory", "Dagster"], parity=["ssis"]),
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
    # Security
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
    _t("compliance", "Compliance", SECURITY, aliases=["SOC 2", "SOC2", "ISO 27001", "GDPR", "HIPAA", "PCI DSS"]),
    # Testing & Observability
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
    _t("servicenow", "ServiceNow", ENTERPRISE),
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
    _t("agile", "Agile", LEADERSHIP, aliases=["Scrum", "Kanban", "SAFe"]),
    _t("budget", "Budget ownership", LEADERSHIP, aliases=["Budget", "P&L", "Cost optimization", "FinOps"]),
    _t(
        "roadmap", "Technical roadmap", LEADERSHIP, aliases=["Roadmap", "Technical strategy", "Architecture governance"]
    ),
]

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
]


def same_family(a: str, b: str) -> bool:
    return any(a in family and b in family for family in FAMILIES)


def _validate() -> None:
    ids = [term.id for term in TERMS]
    duplicates = {i for i in ids if ids.count(i) > 1}
    if duplicates:
        raise ValueError(f"Duplicate Tech KB ids: {sorted(duplicates)}")
    for term in TERMS:
        unknown = [p for p in term.parity if p not in TERMS_BY_ID]
        if unknown:
            raise ValueError(f"{term.id} has unknown parity ids: {unknown}")
        if term.category not in CATEGORIES:
            raise ValueError(f"{term.id} has unknown category {term.category}")
    if UMBRELLAS - TERMS_BY_ID.keys():
        raise ValueError(f"Unknown umbrella ids: {sorted(UMBRELLAS - TERMS_BY_ID.keys())}")
    unknown_family = set().union(*FAMILIES) - TERMS_BY_ID.keys()
    if unknown_family:
        raise ValueError(f"Unknown family ids: {sorted(unknown_family)}")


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
