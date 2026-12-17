"""Values the database can't store never reach it (app/request_text.py): NUL characters and half surrogate pairs in any
text, and ids past the end of an Integer column. On Postgres each of these was a 500."""

import json

import pytest

from app.models import MAX_DB_ID
from app.request_text import _clean_json, clean_text
from tests.test_hiring import JOB, new_job
from tests.test_resumes import DATA
from tests.test_talent import RESUME, pool, txt, upload

TOO_BIG = (MAX_DB_ID + 1, 9_999_999_999, 10**20, -(10**20))


class TestCleaning:
    @pytest.mark.parametrize(
        ("sent", "read"),
        [
            (r'"a\u0000b"', "ab"),
            (r'"half \ud83d pair \uDE00"', "half  pair "),
            (r'"whole \ud83d\ude00 pair"', "whole 😀 pair"),
            # An escaped backslash, then the plain text u0000: nothing to remove.
            (r'"C:\\u0000\\"', "C:\\u0000\\"),
            (r'"\\\u0000x"', "\\x"),
            (r'"line\n\"quoted\" \u00e9"', 'line\n"quoted" é'),
        ],
    )
    def test_json_escapes(self, sent, read):
        assert json.loads(_clean_json(sent.encode())) == read

    def test_plain_text(self):
        assert clean_text("a\x00b\ud800c 😀\n\t") == "abc 😀\n\t"


class TestRequests:
    def test_json_bodies_on_any_route(self, client, admin_headers, user_headers):
        me = client.put("/api/auth/me", json={"name": "Sa\x00rah Chen"}, headers=user_headers)
        assert me.status_code == 200 and me.json()["name"] == "Sarah Chen"
        data = {**DATA, "summary": "Back\x00end", "skills": ["Ka\x00fka"]}
        body = {"title": "My\x00 CV", "source": "form", "data": data}
        saved = client.post("/api/resumes", json=body, headers=user_headers).json()
        assert (saved["title"], saved["data"]["summary"], saved["data"]["skills"]) == ("My CV", "Backend", ["Kafka"])
        job = new_job(client, admin_headers, role="Dev\x00 Lead", jd_html=JOB["jd_html"] + "\x00")
        assert job["role"] == "Dev Lead" and "\x00" not in job["jd_text"]

    def test_query_strings(self, client, user_headers):
        assert client.get("/api/openings?q=%00&location=%00", headers=user_headers).status_code == 200

    def test_uploaded_files(self, client, admin_headers, user_headers):
        nul = txt(name="a\x00sha.txt", text=RESUME.replace("Kubernetes", "Kuber\x00netes"))
        read = client.post("/api/files/text", files={"file": nul}, headers=user_headers).json()
        assert "Kubernetes" in read["text"] and "\x00" not in read["text"]
        out = upload(client, admin_headers, nul, origin="Refer\x00ral").json()
        row = next(r for r in pool(client, admin_headers)["resumes"] if r["id"] == out["results"][0]["id"])
        assert row["origin"] == "Referral" and "\x00" not in row["file_name"]


class TestIds:
    @pytest.mark.parametrize("row_id", TOO_BIG)
    def test_an_impossible_id_in_the_path_is_404(self, client, admin_headers, row_id):
        for method, path in (
            ("get", f"/api/audits/{row_id}"),
            ("get", f"/api/resumes/{row_id}"),
            ("get", f"/api/openings/{row_id}"),
            ("get", f"/api/hiring/jobs/{row_id}"),
            ("delete", f"/api/talent/pool/{row_id}"),
            ("get", f"/api/admin/users/{row_id}"),
        ):
            assert getattr(client, method)(path, headers=admin_headers).status_code == 404, path

    def test_an_impossible_id_elsewhere_is_422(self, client, admin_headers, user_headers):
        job = new_job(client, admin_headers)
        for row_id in TOO_BIG:
            sent = {"json": {"resume_id": row_id}, "headers": user_headers}
            assert client.post(f"/api/openings/{job['id']}/apply", **sent).status_code == 422
            assert client.get(f"/api/jobs/search?resume_id={row_id}", headers=user_headers).status_code == 422
            assert upload(client, admin_headers, txt(), job_id=row_id).status_code == 422
