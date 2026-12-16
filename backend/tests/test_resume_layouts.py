"""The builder's resume reader on layouts people really upload: stacked headings, jobs written as sentences, a
"Current Project" section, client blocks, and LinkedIn's own "Save to PDF"."""

from app.studio import skill_list
from app.studio.rules import improve_bullet, improve_summary, parse_resume_text


def roles(data: dict) -> list[tuple]:
    return [(e["role"], e["company"], e["start"], e["end"], e["current"]) for e in data["experience"]]


def projects(data: dict) -> list[tuple]:
    return [(p["name"], p["org"], p["start"], p["end"], p["current"]) for p in data["projects"]]


def test_role_company_and_city_on_their_own_lines():
    data = parse_resume_text(
        """Ravi Kumar
DevOps Engineer
Bengaluru, Karnataka, India | ravi.k@example.com | linkedin.com/in/ravi-kumar-devops
EXPERIENCE
DevOps Engineer
Wipro Ltd
Bengaluru
01/2022 - Present
• Managed 40 EKS clusters with Terraform
Freshworks
Cloud Support Associate
Chennai, India
06/2018 – 12/2021
• Resolved 1200 tickets a year
PROJECTS
Observability Platform (Client: Volvo) Jan 2024 - Present
• Set up Prometheus and Grafana
Billing Redesign
Freshworks | Apr 2020 - Mar 2021
• Cut checkout steps from 6 to 3
EDUCATION
Bachelor of Engineering in ECE
VTU, Belgaum
2014 - 2018
CGPA: 8.6/10
"""
    )
    assert roles(data) == [
        ("DevOps Engineer", "Wipro Ltd", "2022-01", "", True),
        ("Cloud Support Associate", "Freshworks", "2018-06", "2021-12", False),
    ]
    assert [e["location"] for e in data["experience"]] == ["Bengaluru", "Chennai, India"]
    assert projects(data) == [
        ("Observability Platform", "Volvo", "2024-01", "", True),
        ("Billing Redesign", "Freshworks", "2020-04", "2021-03", False),
    ]
    assert data["education"] == [
        {
            "degree": "Bachelor of Engineering in ECE",
            "school": "VTU, Belgaum",
            "start": "2014",
            "end": "2018",
            "score": "CGPA 8.6/10",
        }
    ]
    assert data["personal"]["location"] == "Bengaluru, Karnataka, India"
    assert data["personal"]["linkedin"] == "linkedin.com/in/ravi-kumar-devops"


def test_jobs_written_as_sentences_and_a_current_project_section():
    data = parse_resume_text(
        """MEENA R
meena.r@example.com
Coimbatore, India
WORK EXPERIENCE
Working as Senior Test Engineer in Zoho Corporation from Aug 2020 to till date.
• Worked with Tata Consultancy Services as a Test Engineer from July 2016 to July 2020.
CURRENT PROJECT
Title: Payroll Suite
Client: Globex
Duration: Feb 2024 to Present
Tools: Selenium, .NET Core
Roles & Responsibilities:
Prepared test cases for payroll
TECHNICAL SKILLS
Languages: Java, Python
Tools: Selenium, Prototyping (Framer, Principle)
EDUCATION
B.E (ECE) from Thiagarajar College of Engineering, Madurai with 78% in 2012
"""
    )
    assert roles(data) == [
        ("Senior Test Engineer", "Zoho Corporation", "2020-08", "", True),
        ("Test Engineer", "Tata Consultancy Services", "2016-07", "2020-07", False),
    ]
    assert projects(data) == [("Payroll Suite", "Globex", "2024-02", "", True)]
    assert data["projects"][0]["skills"] == ["Selenium", ".NET Core"]
    assert data["skills"][:6] == ["Java", "Python", "Selenium", "Prototyping", "Framer", "Principle"]
    assert "R" not in data["skills"]  # the initial in her name and email
    edu = data["education"][0]
    assert (edu["degree"], edu["school"], edu["end"], edu["score"]) == (
        "B.E (ECE)",
        "Thiagarajar College of Engineering, Madurai",
        "2012",
        "78%",
    )


def test_client_projects_under_a_job():
    data = parse_resume_text(
        """Arjun Menon
arjun@example.com | Kochi, Kerala
WORK EXPERIENCE
UST Global, Trivandrum                         Jan 2020 - Present
Senior Software Engineer
Current Project: Claims Hub
Client: Anthem
Duration: Feb 2023 - Present
- Built claim APIs
Previous Project: Policy Portal
Client: Aviva
Duration: Jan 2020 - Jan 2023
- Moved portal to Azure
Mindtree, Bengaluru                            Jun 2016 - Dec 2019
Software Engineer
- Wrote ASP.NET screens
"""
    )
    assert [r[:2] for r in roles(data)] == [
        ("Senior Software Engineer", "UST Global"),
        ("Software Engineer", "Mindtree"),
    ]
    assert projects(data) == [
        ("Claims Hub", "Anthem", "2023-02", "", True),
        ("Policy Portal", "Aviva", "2020-01", "2023-01", False),
    ]


LINKEDIN_EXPORT = """Contact
priya@example.com
www.linkedin.com/in/priya-nair-
12ab34 (LinkedIn)
Top Skills
React
TypeScript
Priya Nair
Frontend Engineer at Razorpay
Chennai, Tamil Nadu, India
Summary
Frontend engineer.
Experience
Razorpay
5 years 3 months
Lead Frontend Engineer
March 2023 - Present (3 years 2 months)
Bengaluru, Karnataka, India
Built the checkout in React.
Frontend Engineer
June 2021 - February 2023 (1 year 9 months)
Freshworks
Software Engineer
June 2018 - May 2021 (3 years)
Chennai
Page 1 of 2
Education
SRM University
Bachelor of Technology - BTech, Computer Science · (2014 - 2018)
"""


def test_linkedin_save_to_pdf():
    data = parse_resume_text(LINKEDIN_EXPORT)
    person = data["personal"]
    assert (person["name"], person["headline"]) == ("Priya Nair", "Frontend Engineer at Razorpay")
    assert person["location"] == "Chennai, Tamil Nadu, India"
    assert person["linkedin"] == "linkedin.com/in/priya-nair-12ab34"
    assert roles(data) == [
        ("Lead Frontend Engineer", "Razorpay", "2023-03", "", True),
        ("Frontend Engineer", "Razorpay", "2021-06", "2023-02", False),
        ("Software Engineer", "Freshworks", "2018-06", "2021-05", False),
    ]
    assert data["experience"][0]["bullets"] == ["Built the checkout in React."]
    assert data["skills"] == ["React", "TypeScript"]
    edu = data["education"][0]
    assert (edu["school"], edu["degree"], edu["start"]) == (
        "SRM University",
        "Bachelor of Technology - BTech, Computer Science",
        "2014",
    )


class TestWriting:
    """The built-in writer (no AI key): a paragraph made only of the resume's own facts."""

    DATA = parse_resume_text(
        """Karthik Subramanian
Senior Java Developer at Cognizant
karthik@example.com | Chennai, India
SUMMARY
Java developer in banking.
EXPERIENCE
Cognizant Technology Solutions | Senior Associate | Jun 2021 - Present
- Built Spring Boot microservices for payments used by 2M customers
- Led 6 developers
PROJECTS
Project: Core Banking Migration
Client: Standard Chartered Bank
Duration: Jan 2023 - Till Date
SKILLS
Java, Spring Boot, Kafka, Oracle
"""
    )

    def test_a_short_summary_is_written_from_the_resumes_facts(self):
        out = improve_summary(self.DATA)
        assert out.startswith("Senior Java Developer with ")
        assert "in banking at Cognizant Technology Solutions, specialising in Java, Spring Boot, Kafka, Oracle" in out
        assert "Built Spring Boot microservices for payments used by 2M customers and led 6 developers." in out
        assert "Currently working on Core Banking Migration for Standard Chartered Bank." in out

    def test_a_summary_that_fits_keeps_the_persons_words(self):
        own = (
            "Java developer who has spent eight years building payment systems for two large banks, from settlement "
            "engines to customer apps, and who enjoys taking a slow legacy service and turning it into something the "
            "support team no longer has to think about, usually with kafka in the middle."
        )
        assert improve_summary({**self.DATA, "summary": own}) == own.replace("kafka", "Kafka")

    def test_a_java_developer_is_not_offered_dotnet_skills(self):
        out = skill_list.suggest(self.DATA)
        skills = [*out["found"], *out["related"]]
        assert "Docker" in skills
        assert not {"C#", ".NET", "ASP.NET"} & set(skills)

    def test_technology_names_get_their_capitals(self):
        assert improve_bullet("built 4 pipelines in jenkins on aws").endswith("in Jenkins on AWS")
        assert "node.js" in improve_bullet("built 4 services in node.js")  # left as typed, not "node.JS"
