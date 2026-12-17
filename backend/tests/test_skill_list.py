"""The resume's skills list: 15 at most, the best backed first, and suggestions that rest on the resume."""

from app.studio import skill_list


def person(**over) -> dict:
    data = {
        "level": "Experienced",
        "personal": {"name": "Asha Rao", "headline": "Backend Engineer"},
        "summary": "",
        "skills": [],
        "experience": [
            {
                "role": "Backend Engineer",
                "company": "Acme",
                "bullets": ["Built Go services on PostgreSQL", "Set up GitHub Actions for 12 repos"],
            }
        ],
        "projects": [{"name": "Shop app", "skills": ["Flutter"]}],
    }
    return {**data, **over}


class TestTidy:
    def test_levels_and_lead_ins_are_dropped_and_repeats_merged(self):
        assert skill_list.tidy(["RAG basics", "Working knowledge of SQL", "Python (advanced)", "python"]) == [
            "RAG",
            "SQL",
            "Python",
        ]

    def test_short_languages_stay(self):
        assert skill_list.tidy(["C", "R", "x"]) == ["C", "R"]


class TestLimit:
    MANY = [*(f"Filler topic number {i}" for i in range(20)), "Go", "PostgreSQL", "Flutter"]

    def test_the_skills_the_work_shows_are_kept(self):
        out = skill_list.limit(person(skills=self.MANY))
        assert len(out["skills"]) == skill_list.MAX_SKILLS
        assert {"Go", "PostgreSQL", "Flutter"} <= set(out["skills"])
        assert not set(out["skills"]) & set(out["moreSkills"])

    def test_a_short_list_is_left_alone(self):
        out = skill_list.limit(person(skills=["Go", "Docker"]))
        assert out["skills"] == ["Go", "Docker"] and out["moreSkills"] == []

    def test_a_skill_inside_another_does_not_push_out_a_real_one(self):
        ranked = skill_list.rank(person(skills=["Go unit tests", "Go", "PostgreSQL"]))
        assert ranked == ["Go", "PostgreSQL", "Go unit tests"]


class TestSuggest:
    def test_each_suggestion_says_where_the_resume_shows_it(self):
        out = skill_list.suggest(person(skills=["Go"]))
        assert out["reasons"]["PostgreSQL"] == "Named in Acme"
        assert out["reasons"]["Flutter"] == "Named in Shop app"
        assert out["found"] == list(out["reasons"]) and "Go" not in out["found"]

    def test_nothing_is_invented_for_an_empty_resume(self):
        assert skill_list.suggest({}) == {"found": [], "reasons": {}, "related": [], "role": ""}
