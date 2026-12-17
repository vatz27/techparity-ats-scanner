"""Structured-output schemas Claude must fill. Constrained decoding guarantees the JSON matches them."""

from typing import Literal

from pydantic import BaseModel, Field

Kind = Literal["skill", "tool", "domain_knowledge", "experience", "education", "certification", "soft_skill"]
Importance = Literal["must", "nice"]
Status = Literal["met", "equivalent", "partial", "missing"]
DomainFit = Literal["same", "adjacent", "different"]
Seniority = Literal["intern", "entry", "mid", "senior", "lead", "executive"]


class Requirement(BaseModel):
    id: str = Field(description='Sequential id: "R1", "R2", ...')
    text: str = Field(description="The requirement in one short sentence, close to the job description's wording")
    label: str = Field(
        description='2-5 word name for the requirement, e.g. "EHR systems", "Kubernetes", "2+ years in hospitals"'
    )
    kind: Kind
    importance: Importance
    keywords: list[str] = Field(
        description="Exact terms an ATS keyword filter would search for: the canonical term first, then common "
        "variants and abbreviations. Empty for soft skills."
    )


class JdExtraction(BaseModel):
    role_title: str
    domain: str = Field(
        description='The professional field, e.g. "Healthcare operations", "Backend software engineering"'
    )
    seniority: Seniority
    requirements: list[Requirement]


class RequirementMatch(BaseModel):
    id: str = Field(description="The requirement id this result is for")
    status: Status
    evidence: list[str] = Field(
        description="Up to 2 quotes copied character-for-character from the resume that support the status. "
        "Empty when status is missing."
    )
    resume_equivalent: str = Field(description='For equivalent or partial: what the resume shows instead. Otherwise ""')
    reason: str = Field(description="One sentence explaining the status")


class LineMatch(BaseModel):
    id: str
    status: Status
    line: int


class SecondLook(BaseModel):
    matches: list[LineMatch]


class Advice(BaseModel):
    kind: Literal["terminology", "missing", "seniority", "domain", "impact"]
    title: str
    detail: str


class MatchResult(BaseModel):
    resume_domain: str
    domain_fit: DomainFit
    domain_reason: str
    matches: list[RequirementMatch]
    recommendations: list[Advice]
