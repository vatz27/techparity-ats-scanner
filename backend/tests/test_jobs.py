"""Live job search (/api/jobs/search). The job boards are faked: no test touches the network."""

import pytest

from app.studio import boards as company_boards
from app.studio import jobs
from tests.test_resumes import DATA, create, employer_only

HIMALAYAS = {
    "jobs": [
        {
            "title": "Senior Backend Engineer (Python)",
            "companyName": "Globex",
            "companyLogo": "https://x/logo.png",
            "locationRestrictions": ["India"],
            "applicationLink": "https://himalayas.app/jobs/1",
            "pubDate": 1764460800,
            "minSalary": 50000,
            "maxSalary": 70000,
            "currency": "USD",
            "categories": ["Engineering"],
            "seniority": ["Senior"],
            "description": "<p>Build services in Python with Kafka, PostgreSQL, Docker and Kubernetes. 5+ years.</p>",
        },
        {
            "title": "Python Developer",
            "companyName": "Evil",
            "applicationLink": "javascript:alert(1)",
            "locationRestrictions": [],
            "description": "Python",
        },
    ]
}
REMOTIVE = {
    "jobs": [
        {
            "title": "Python Data Engineer",
            "company_name": "Initech",
            "candidate_required_location": "Worldwide",
            "url": "https://remotive.com/jobs/2",
            "publication_date": "2026-11-20T10:00:00",
            "tags": ["python", "spark"],
            "description": "Python, Spark and Airflow on AWS.",
        },
        {
            "title": "Account Manager",
            "company_name": "Sales Co",
            "candidate_required_location": "Worldwide",
            "url": "https://remotive.com/jobs/3",
            "description": "Sell things.",
        },
    ]
}
BOARD = company_boards.GREENHOUSE.format(next(iter(company_boards.GREENHOUSE_BOARDS)))
GREENHOUSE = {
    "jobs": [
        {"id": 7, "title": "Backend Engineer II", "location": {"name": "Bengaluru"}, "absolute_url": "https://b.io/7"},
        {"id": 8, "title": "Nurse", "location": {"name": "Pune"}, "absolute_url": "https://b.io/8"},
    ]
}


@pytest.fixture
def boards(monkeypatch):
    jobs.clear_cache()
    calls = []

    def fake(url, params=None):
        calls.append((url, params))
        if "himalayas" in url:
            return HIMALAYAS
        if "remotive" in url:
            return REMOTIVE
        if "jobicy" in url:
            raise TimeoutError("timed out")
        if url == BOARD:
            return GREENHOUSE
        if url == f"{BOARD}/7":
            return {"content": "&lt;p&gt;Python, Kafka and PostgreSQL services. 3+ years.&lt;/p&gt;"}
        return {"data": []}

    monkeypatch.setattr(jobs, "fetch_json", fake)
    yield calls
    jobs.clear_cache()


def search(client, headers, **params):
    return client.get("/api/jobs/search", params=params, headers=headers)


class TestSearch:
    def test_results_sources_and_links(self, client, user_headers, boards):
        response = search(client, user_headers, role="Python", country="India")
        assert response.status_code == 200, response.text
        out = response.json()
        titles = [j["title"] for j in out["jobs"]]
        assert "Senior Backend Engineer (Python)" in titles and "Python Data Engineer" in titles
        assert "Account Manager" not in titles
        assert "Python Developer" not in titles  # its only link was not http(s)
        assert out["total"] == len(out["jobs"])
        sources = {s["name"]: s for s in out["sources"]}
        assert sources["Jobicy"] == {"name": "Jobicy", "ok": False, "count": 0}
        assert sources["Himalayas"]["ok"] is True and sources["Himalayas"]["count"] == 2
        assert {link["name"] for link in out["links"]} >= {"LinkedIn Jobs", "Indeed", "Naukri"}
        job = next(j for j in out["jobs"] if j["source"] == "Himalayas")
        assert set(job) >= {
            "id",
            "source",
            "title",
            "company",
            "location",
            "remote",
            "url",
            "posted_at",
            "salary",
            "tags",
            "level",
            "snippet",
            "logo",
            "fit",
        }
        assert job["fit"] is None and job["salary"] == "USD 50,000–70,000" and "text" not in job

    def test_only_search_terms_leave_the_server(self, client, user_headers, boards):
        resume = create(client, user_headers)
        search(client, user_headers, role="Python", resume_id=resume["id"])
        sent = " ".join(str(params) for _, params in boards)
        assert "Pat Lee" not in sent and "pat@example.com" not in sent and "Acme" not in sent

    def test_fit_against_a_resume(self, client, user_headers, boards):
        resume = create(client, user_headers, data=DATA)
        out = search(client, user_headers, role="Python", resume_id=resume["id"]).json()
        job = next(j for j in out["jobs"] if j["source"] == "Himalayas")
        fit = job["fit"]
        assert set(fit) == {"score", "label", "matched", "partial", "missing", "total", "title_pct", "tips"}
        assert {"Python", "Kafka", "PostgreSQL"} <= set(fit["matched"]) and "Docker" in fit["missing"]
        assert 5 <= fit["score"] <= 99

    def test_cached_for_15_minutes(self, client, user_headers, boards):
        search(client, user_headers, role="Python")
        count = len(boards)
        search(client, user_headers, role="Python")
        again = [url for url, _ in boards[count:]]
        assert again and all("jobicy" in url for url in again)  # only the failed source is asked again

    def test_several_experience_levels_keep_a_job_matching_any(self, client, user_headers, boards):
        def titles(level: str) -> set[str]:
            response = search(client, user_headers, role="Python", level=level)
            assert response.status_code == 200, response.text
            return {j["title"] for j in response.json()["jobs"]}

        both = {"Senior Backend Engineer (Python)", "Python Data Engineer"}
        assert titles("Fresher") == set()
        assert titles("Fresher,Experienced") == both
        assert titles("Fresher, Experienced ,Manager") == both  # spaces around the commas are fine
        assert titles("Manager,Director & Executive") == set()
        assert titles("Someone,Else") == both  # unknown levels are ignored, not an empty search

    def test_a_resume_alone_searches_the_persons_own_titles(self, client, user_headers, boards):
        resume = create(client, user_headers, data=DATA)
        response = search(client, user_headers, resume_id=resume["id"])
        assert response.status_code == 200, response.text
        out = response.json()
        assert out["searched"][0] == "Backend Engineer"
        titles = [j["title"] for j in out["jobs"]]
        assert "Senior Backend Engineer (Python)" in titles and "Account Manager" not in titles
        scores = [j["fit"]["score"] for j in out["jobs"]]
        assert min(scores) >= jobs.MIN_FIT
        sent = " ".join(str(params) for _, params in boards)
        assert "Pat Lee" not in sent and "Acme" not in sent and "Chennai" not in sent

    def test_company_pages_are_searched_and_read(self, client, user_headers, boards):
        resume = create(client, user_headers, data=DATA)
        out = search(client, user_headers, resume_id=resume["id"], country="India").json()
        job = next(j for j in out["jobs"] if j["source"] == "Company site")
        assert job["title"] == "Backend Engineer II" and job["company"] and "Kafka" in job["fit"]["matched"]
        assert not {"detail", "text", "places", "title_sim"} & set(job)
        assert "Nurse" not in [j["title"] for j in out["jobs"]]

    def test_needs_a_role_or_technology(self, client, user_headers, boards):
        response = search(client, user_headers)
        assert response.status_code == 422 and "role or a technology" in response.json()["detail"]
        assert search(client, user_headers, role="x" * 81).status_code == 422

    def test_someone_elses_resume_is_404(self, client, user_headers, admin_headers, boards):
        resume = create(client, admin_headers)
        assert search(client, user_headers, role="Python", resume_id=resume["id"]).status_code == 404

    def test_side_and_sign_in(self, client, admin_headers, boards):
        assert client.get("/api/jobs/search", params={"role": "Python"}).status_code == 401
        headers = employer_only(client, admin_headers)
        assert search(client, headers, role="Python").status_code == 403


@pytest.mark.parametrize(
    ("title", "query"),
    [
        ("Senior Software Engineer II @ Acme | Remote", "Software Engineer"),
        ("SDE-1 (Software Development Engineer)", "Software Development Engineer"),
        ("DevOps Engineer (Azure)", "DevOps Engineer"),
    ],
)
def test_a_title_becomes_a_plain_search(title, query):
    assert jobs._plain_title(title) == query
