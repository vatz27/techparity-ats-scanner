# ruff: noqa: E501
"""Job-role catalogue, career-level inference, role matching and completeness (ported from Profiletemplate)."""

import re
from datetime import date

from app.studio.readiness import dicts
from app.studio.text import lines_of, plain, plain_data

LEVELS = ["Fresher", "Experienced", "Manager", "Director & Executive"]
DOMAINS = ["Technology", "Engineering", "Finance", "Healthcare", "Creative & Design", "Sales & Marketing",
           "HR & Operations", "Academic", "Legal & Consulting", "Education"]  # fmt: skip

# (title, domain, level, skills)
ROLES = [
    ("Senior Full-Stack Engineer", "Technology", "Experienced", ["React", "TypeScript", "Node.js", "Python", "PostgreSQL", "AWS", "Docker", "REST", "GraphQL", "CI/CD"]),
    ("Backend Engineer (Python)", "Technology", "Experienced", ["Python", "FastAPI", "Django", "PostgreSQL", "Redis", "Docker", "AWS", "REST", "Kafka", "Microservices"]),
    ("Backend Engineer (Java)", "Technology", "Experienced", ["Java", "Spring Boot", "Kafka", "PostgreSQL", "Microservices", "REST", "Docker", "Kubernetes", "AWS", "CI/CD"]),
    ("Frontend Engineer", "Technology", "Experienced", ["React", "TypeScript", "JavaScript", "CSS", "Next.js", "Redux", "Testing", "Accessibility", "GraphQL", "Performance"]),
    (".NET Developer", "Technology", "Experienced", [".NET", "C#", "ASP.NET", "SQL Server", "Entity Framework", "Web API", "Azure", "Microservices", "Azure DevOps", "REST"]),
    (".NET Solution Architect", "Technology", "Manager", [".NET", "C#", "Azure", "Architecture", "Microservices", "ASP.NET", "SQL Server", "Azure DevOps", "Stakeholder Management", "Security"]),
    ("Cloud Solutions Architect (Azure)", "Engineering", "Manager", ["Azure", "Architecture", "Azure Functions", "Kubernetes", "Terraform", "Networking", "Security", "Azure DevOps", "Cost Optimization", "Microservices"]),
    ("Technical Lead", "Technology", "Manager", ["Leadership", "Architecture", "Code Reviews", "Mentoring", "Agile", "CI/CD", "Microservices", "Stakeholder Management", "Delivery", "Azure"]),
    ("Data Engineer", "Technology", "Experienced", ["Python", "SQL", "Spark", "Airflow", "PostgreSQL", "AWS", "Kafka", "dbt", "ETL", "Data Modeling"]),
    ("Machine Learning Engineer", "Technology", "Experienced", ["Python", "PyTorch", "TensorFlow", "MLOps", "SQL", "Docker", "AWS", "LLMs", "Statistics", "Pandas"]),
    ("DevOps / Platform Engineer", "Engineering", "Experienced", ["AWS", "Docker", "Kubernetes", "Terraform", "CI/CD", "Linux", "Monitoring", "Python", "Bash", "Helm"]),
    ("Solutions Architect", "Engineering", "Manager", ["AWS", "Architecture", "Microservices", "Kubernetes", "Security", "Docker", "Terraform", "Stakeholder Management", "Cost Optimization", "Networking"]),
    ("Security Engineer", "Technology", "Experienced", ["Security", "SIEM", "Threat Modeling", "IAM", "AWS", "Python", "Incident Response", "Networking", "Compliance", "Vulnerability Management"]),
    ("Mechanical Design Engineer", "Engineering", "Experienced", ["AutoCAD", "SolidWorks", "GD&T", "FEA", "Product Design", "Manufacturing", "Prototyping", "DFM", "Six Sigma", "MATLAB"]),
    ("Engineering Manager", "Technology", "Manager", ["Leadership", "Hiring", "Mentoring", "Agile", "Architecture", "Stakeholder Management", "Roadmapping", "Code Reviews", "AWS", "Delivery"]),
    ("Director of Engineering", "Technology", "Director & Executive", ["Leadership", "Strategy", "Budgeting", "Hiring", "Org Design", "Stakeholder Management", "Roadmapping", "Architecture", "Delivery", "P&L"]),
    ("Chief Technology Officer", "Technology", "Director & Executive", ["Strategy", "Leadership", "Board Reporting", "Architecture", "Budgeting", "M&A", "Org Design", "Security", "Innovation", "P&L"]),
    ("Product Manager", "Technology", "Manager", ["Product Strategy", "Roadmapping", "Analytics", "User Research", "Agile", "Stakeholder Management", "SQL", "A/B Testing", "PRD", "Go-to-market"]),
    ("Financial Analyst", "Finance", "Experienced", ["Excel", "Financial Modeling", "Forecasting", "SQL", "Power BI", "Valuation", "Budgeting", "Accounting", "Variance Analysis", "Reporting"]),
    ("Finance Manager", "Finance", "Manager", ["Budgeting", "Forecasting", "Financial Reporting", "IFRS", "Team Leadership", "Excel", "Cash Flow", "Audit", "Stakeholder Management", "ERP"]),
    ("Chief Financial Officer", "Finance", "Director & Executive", ["Strategy", "Fundraising", "M&A", "Board Reporting", "P&L", "Risk Management", "Treasury", "Compliance", "Leadership", "Investor Relations"]),
    ("Staff Nurse", "Healthcare", "Experienced", ["Patient Care", "Clinical Assessment", "Medication Administration", "EMR", "BLS", "Infection Control", "Care Planning", "Documentation", "Triage", "Patient Education"]),
    ("Clinical Data Coordinator", "Healthcare", "Experienced", ["Clinical Trials", "GCP", "EDC", "Medical Terminology", "Data Management", "Excel", "Regulatory Compliance", "SAS", "Documentation", "HIPAA"]),
    ("UI/UX Designer", "Creative & Design", "Experienced", ["Figma", "User Research", "Prototyping", "Design Systems", "Wireframing", "Accessibility", "Usability Testing", "Interaction Design", "CSS", "Visual Design"]),
    ("Graphic Designer", "Creative & Design", "Fresher", ["Photoshop", "Illustrator", "InDesign", "Typography", "Branding", "Layout", "Figma", "Color Theory", "Print Design", "Social Media"]),
    ("Sales Executive", "Sales & Marketing", "Experienced", ["Lead Generation", "CRM", "Negotiation", "Cold Calling", "Pipeline Management", "Closing", "Salesforce", "Account Management", "Presentation", "Forecasting"]),
    ("Regional Sales Manager", "Sales & Marketing", "Manager", ["Team Leadership", "Sales Strategy", "Forecasting", "CRM", "Key Accounts", "Negotiation", "Territory Planning", "Coaching", "Revenue Growth", "Salesforce"]),
    ("VP of Sales", "Sales & Marketing", "Director & Executive", ["Revenue Strategy", "Leadership", "Forecasting", "Enterprise Sales", "Go-to-market", "P&L", "Hiring", "Partnerships", "CRM", "Board Reporting"]),
    ("Digital Marketing Manager", "Sales & Marketing", "Manager", ["SEO", "SEM", "Google Analytics", "Content Strategy", "Social Media", "Email Marketing", "A/B Testing", "CRM", "Copywriting", "Budgeting"]),
    ("HR Business Partner", "HR & Operations", "Manager", ["Talent Acquisition", "Employee Relations", "HRIS", "Performance Management", "Onboarding", "Compliance", "Stakeholder Management", "Compensation", "Training", "Labour Law"]),
    ("Operations Manager", "HR & Operations", "Manager", ["Process Improvement", "Lean", "Supply Chain", "Budgeting", "KPIs", "Vendor Management", "Team Leadership", "ERP", "Six Sigma", "Logistics"]),
    ("Research Associate", "Academic", "Experienced", ["Research", "Statistics", "Python", "R", "Literature Review", "Academic Writing", "Data Analysis", "Experiment Design", "LaTeX", "Presentation"]),
    ("Assistant Professor", "Academic", "Manager", ["Teaching", "Research", "Curriculum Design", "Publications", "Grant Writing", "Mentoring", "Academic Writing", "Statistics", "Presentation", "Peer Review"]),
    ("Teacher", "Education", "Experienced", ["Lesson Planning", "Classroom Management", "Curriculum Design", "Assessment", "Differentiated Instruction", "EdTech", "Communication", "Mentoring", "Parent Engagement", "Child Development"]),
    ("Management Consultant", "Legal & Consulting", "Experienced", ["Problem Solving", "Financial Modeling", "Stakeholder Management", "PowerPoint", "Market Research", "Strategy", "Excel", "Presentation", "Change Management", "Analytics"]),
    ("Corporate Lawyer", "Legal & Consulting", "Experienced", ["Contract Drafting", "Legal Research", "Due Diligence", "M&A", "Compliance", "Negotiation", "Corporate Law", "Litigation", "Regulatory", "Client Advisory"]),
    ("Graduate Software Trainee", "Technology", "Fresher", ["Java", "Python", "SQL", "Git", "Data Structures", "Algorithms", "HTML", "CSS", "JavaScript", "Problem Solving"]),
    ("Graduate Engineer Trainee", "Engineering", "Fresher", ["AutoCAD", "MATLAB", "Problem Solving", "Teamwork", "Excel", "Technical Drawing", "Project Management", "Communication", "Quality Control", "Safety"]),
    ("Management Trainee", "HR & Operations", "Fresher", ["Communication", "Excel", "Problem Solving", "Teamwork", "Presentation", "Analytics", "Project Management", "Time Management", "Leadership", "Adaptability"]),
]  # fmt: skip
SKILL_DICT = sorted({s for r in ROLES for s in r[3]})
DIRECTOR_RE = re.compile(
    r"\b(director|vp|vice president|head of|chief|cxo|ceo|cto|cfo|coo|cmo|founder|president|partner)\b", re.I
)
MANAGER_RE = re.compile(r"\b(manager|lead|principal|supervisor|architect)\b", re.I)


def _bounded(pattern: str) -> re.Pattern:
    return re.compile(r"(?<![A-Za-z])" + re.escape(pattern) + r"(?![A-Za-z])", re.I)


def years_experience(data: dict) -> int:
    starts = []
    for e in dicts(data.get("experience")):
        match = re.match(r"(\d{4})(?:-(\d{1,2}))?", str(e.get("start") or ""))
        if match:
            month = min(max(int(match.group(2) or 1), 1), 12)
            starts.append(date(int(match.group(1)), month, 1))
    if not starts:
        return 0
    return max(0, (date.today() - min(starts)).days // 365)


def infer_level(data: dict) -> str:
    if data.get("level") in LEVELS:
        return data["level"]
    personal = data.get("personal") if isinstance(data.get("personal"), dict) else {}
    titles = " ".join(
        [plain(personal.get("headline"))] + [plain(e.get("role")) for e in dicts(data.get("experience"))[:2]]
    )
    yrs = years_experience(data)
    if DIRECTOR_RE.search(titles) and yrs >= 8:
        return "Director & Executive"
    if MANAGER_RE.search(titles) and yrs >= 4:
        return "Manager"
    if yrs < 2:
        return "Fresher"
    return "Experienced"


def match_roles(data: dict, top: int = 8) -> list[dict]:
    """Catalogue roles ranked by how many of their skills the resume lists (or mentions), plus title, domain and
    level fit: [{title, domain, level, pct, matched, missing}]."""
    mine = {s.lower() for s in lines_of(data.get("skills"))}
    text = str(plain_data(data)).lower()
    personal = data.get("personal") if isinstance(data.get("personal"), dict) else {}
    head = plain(personal.get("headline")).lower()
    level = infer_level(data)
    out = []
    for title, domain, lvl, skills in ROLES:
        got, matched, missing = 0.0, [], []
        for skill in skills:
            if skill.lower() in mine:
                got += 1
                matched.append(skill)
            elif _bounded(skill).search(text):
                got += 0.6
                matched.append(skill)
            else:
                missing.append(skill)
        pct = got / len(skills) * 80
        if any(len(w) > 3 and w in head for w in re.split(r"\W+", title.lower())):
            pct += 10
        if domain == data.get("domain"):
            pct += 4
        if lvl == level:
            pct += 6
        out.append({"title": title, "domain": domain, "level": lvl, "pct": min(98, round(pct)),
                    "matched": matched, "missing": missing})  # fmt: skip
    out.sort(key=lambda r: -r["pct"])
    return out[:top]


def match_roles_for_job(role: str, skills: list[str], top: int = 8) -> list[dict]:
    """Catalogue roles for a job description (employer side): its skills and title against each role."""
    have = {s.lower() for s in skills}
    words = {w for w in re.split(r"\W+", role.lower()) if len(w) > 2}
    out = []
    for title, domain, lvl, rskills in ROLES:
        matched = [
            s for s in rskills if s.lower() in have or any(s.lower() in h or h in s.lower() for h in have if len(h) > 2)
        ]
        pct = len(matched) / len(rskills) * 80
        title_words = {w for w in re.split(r"\W+", title.lower()) if len(w) > 2}
        if words and title_words:
            pct += 20 * len(words & title_words) / len(title_words)
        out.append({"title": title, "domain": domain, "level": lvl, "pct": min(98, round(pct)), "matched": matched,
                    "missing": [s for s in rskills if s not in matched]})  # fmt: skip
    out.sort(key=lambda r: -r["pct"])
    return [r for r in out[:top] if r["pct"] > 0]


def completeness(data: dict) -> int:
    personal = data.get("personal") if isinstance(data.get("personal"), dict) else {}
    parts = [
        plain(personal.get("name")).strip(),
        plain(personal.get("email")).strip(),
        plain(personal.get("phone")).strip(),
        plain(personal.get("headline")).strip(),
        plain(data.get("summary")).strip(),
        dicts(data.get("experience")) or (data.get("level") == "Fresher" and dicts(data.get("projects"))),
        dicts(data.get("education")),
        len(lines_of(data.get("skills"))) >= 5,
        dicts(data.get("projects")) or dicts(data.get("certifications")),
        lines_of(data.get("languages")),
    ]
    return round(sum(1 for x in parts if x) / len(parts) * 100)


def find_keywords(text: str) -> list[str]:
    return [s for s in SKILL_DICT if _bounded(s).search(text)]
