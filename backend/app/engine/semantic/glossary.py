"""Common professional acronyms and their meanings.

Embedding models handle spelled-out phrases well but not bare acronyms ("EMR" vs "EHR"), so text is expanded
with these meanings before it is embedded. Extend freely: one line per acronym, no other change needed.
"""

import re

GLOSSARY = {
    # Healthcare
    "EHR": "electronic health record",
    "SDE": "software development engineer",
    "SWE": "software engineer",
    "EMR": "electronic medical record",
    "ICU": "intensive care unit",
    "ACLS": "advanced cardiovascular life support",
    "BLS": "basic life support",
    "HIPAA": "patient health information privacy law",
    "ICD-10": "diagnosis coding",
    "CPT": "medical procedure coding",
    "RN": "registered nurse",
    "OPD": "outpatient department",
    "NABH": "hospital accreditation standards",
    "NABL": "laboratory accreditation standards",
    "DMLT": "diploma in medical laboratory technology",
    "MLT": "medical laboratory technology",
    "LIS": "laboratory information system",
    "QC": "quality control",
    "IQC": "internal quality control",
    # HR
    "HR": "human resources",
    "HRIS": "human resources information system",
    "HRMS": "human resources management system",
    "ATS": "applicant tracking system",
    "L&D": "learning and development",
    "SHRM-CP": "human resources professional certification",
    "HRBP": "human resources business partner",
    "CIPD": "human resources professional qualification",
    # Finance
    "GL": "general ledger",
    "AP": "accounts payable",
    "AR": "accounts receivable",
    "FRS 102": "UK generally accepted accounting principles (UK GAAP)",
    "FRS 105": "UK generally accepted accounting principles (UK GAAP)",
    "IFRS": "international financial reporting standards",
    "GAAP": "generally accepted accounting principles",
    "CPA": "certified public accountant",
    "ACCA": "chartered certified accountant qualification",
    "GST": "goods and services tax",
    "TDS": "tax deducted at source",
    "VAT": "value added tax",
    "FP&A": "financial planning and analysis",
    # Sales and marketing
    "CRM": "customer relationship management",
    "SEO": "search engine optimisation",
    "SEM": "search engine marketing",
    "PPC": "pay-per-click search advertising",
    "CAC": "customer acquisition cost",
    "ROAS": "return on ad spend",
    "CPA/CPL": "cost per acquisition or lead",
    "BI": "business intelligence",
    "KPI": "key performance indicator",
    "B2B": "business to business",
    "SaaS": "software as a service",
    "GA4": "Google Analytics",
    "ARR": "annual recurring revenue, software as a service subscriptions",
    "MRR": "monthly recurring revenue, software as a service subscriptions",
    "SDR": "sales development representative",
    "D2C": "direct to consumer",
    "B2C": "business to consumer",
    # Operations and general
    "ERP": "enterprise resource planning",
    "SLA": "service level agreement",
    "SOP": "standard operating procedure",
    "QA": "quality assurance",
    "PMP": "project management professional certification",
    "RFQ": "request for quotation",
    "CIPS": "procurement and supply professional qualification",
    "ITIL": "IT service management framework",
    # Engineering and construction
    "PLC": "programmable logic controller",
    "VFD": "variable frequency drive",
    "BBS": "bar bending schedule",
    "BOQ": "bill of quantities",
    # Tech
    "CI/CD": "continuous integration and delivery",
    "LCP": "largest contentful paint, Core Web Vitals page speed",
    "INP": "interaction to next paint, Core Web Vitals page speed",
    "CLS": "cumulative layout shift, Core Web Vitals page speed",
    "Core Web Vitals": "LCP, INP and CLS page speed",
    "TestFlight": "App Store release testing",
    "DSA": "data structures and algorithms",
    "LeetCode": "data structures and algorithms problems",
    "IaC": "infrastructure as code",
    "ML": "machine learning",
    "CV": "computer vision",
    "NLP": "natural language processing",
    "ETL": "extract transform load data pipelines",
    "EC2": "Amazon Elastic Compute Cloud virtual servers",
    "S3": "Amazon Simple Storage Service object storage",
    "RDS": "Amazon Relational Database Service managed databases",
    "IAM": "identity and access management",
    "VPC": "virtual private cloud network",
}

_PATTERN = re.compile(
    r"(?<![A-Za-z0-9])(" + "|".join(re.escape(k) for k in sorted(GLOSSARY, key=len, reverse=True)) + r")(?![A-Za-z0-9])"
)


def expand(text: str) -> str:
    """Append the meaning after each known acronym: "EMR system" -> "EMR (electronic medical record) system"."""
    return _PATTERN.sub(lambda m: f"{m.group(1)} ({GLOSSARY[m.group(1)]})", text)


def meaning(acronym: str) -> str | None:
    return GLOSSARY.get(acronym)
