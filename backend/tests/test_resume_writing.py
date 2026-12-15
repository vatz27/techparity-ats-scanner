"""Resume writing help without Claude: "Fix the flagged items" must clear what it can fix, and the summary writer
must give one professional paragraph in range."""

from app.studio import ai, readiness, rules

LONG = " ".join(
    f"Point {i}: delivered platform work across cloud, automation and reliability for clients." for i in range(14)
)


def resume(**over) -> dict:
    data = {
        "level": "Experienced",
        "personal": {
            "name": "Asha Rao",
            "headline": "Senior DevOps Engineer",
            "email": "asha@example.com",
            "phone": "+91 98765 43210",
            "location": "Chennai",
            "linkedin": "linkedin.com/in/asha",
        },
        "summary": LONG,
        "skills": ["AWS", "Kubernetes", "Terraform", "Jenkins", "Docker", "Python", "Ansible", "Linux"],
        "education": [{"degree": "BE", "school": "Anna University", "start": "", "end": "", "score": ""}],
        "experience": [
            {
                "role": "DevOps Engineer",
                "company": "Kyndryl",
                "location": "",
                "start": "2021-01",
                "end": "",
                "current": True,
                "bullets": [
                    "Client: Standard Chartered | Singapore",
                    "Responsible for the CI/CD pipelines for microservices",
                    "Monitoring production clusters using Prometheus and Grafana",
                    "Troubleshooting incidents and doing root cause analysis",
                ],
            },
            {
                "role": "Engineer",
                "company": "IBM",
                "location": "",
                "start": "2018-06",
                "end": "2020-12",
                "current": False,
                "bullets": ["Created Ansible playbooks. Patched 300 Linux servers every month without downtime"],
            },
        ],
    }
    data.update(over)
    return data


def failing(data: dict) -> set[str]:
    return {c["id"] for c in readiness.ats(data)["checks"] if not c["ok"]}


class TestFixFlaggedItems:
    def test_clears_summary_verbs_and_impact(self):
        data = resume()
        assert {"summary", "quantified", "verbs", "bullets_count"} <= failing(data)
        out = ai.improve("fix_all", data, None)
        assert out["mode"] == "rules"
        assert not {"summary", "quantified", "verbs"} & failing(out["after"])

    def test_splits_a_two_sentence_bullet_when_a_role_is_short(self):
        out = ai.improve("fix_all", resume(), None)["after"]
        ibm = out["experience"][1]["bullets"]
        assert len(ibm) == 2 and ibm[0].startswith("Created Ansible playbooks") and "300" in ibm[1]

    def test_says_which_blanks_to_fill(self):
        out = ai.improve("fix_all", resume(), None)["after"]
        label = next(c["label"] for c in readiness.ats(out)["checks"] if c["id"] == "quantified")
        assert "[placeholder" in label and "real numbers" in label

    def test_label_lines_stay_and_are_not_counted(self):
        out = ai.improve("fix_all", resume(), None)["after"]
        assert out["experience"][0]["bullets"][0] == "Client: Standard Chartered | Singapore"
        assert readiness.achievement_lines(out["experience"][0])[0].startswith("Led")


class TestVerbs:
    def test_any_past_tense_action_verb_counts(self):
        assert readiness.is_strong("Monitored 40 clusters")
        assert readiness.is_strong("Troubleshot outages")
        assert not readiness.is_strong("Worked on the portal")
        assert not readiness.is_strong("Responsible for builds")

    def test_gerunds_become_past_tense_on_both_sides_of_and(self):
        assert rules.improve_bullet("Troubleshooting incidents and doing root cause analysis").startswith(
            "Troubleshot incidents and performed root cause analysis"
        )


class TestSummary:
    def test_a_long_summary_is_condensed_in_the_persons_words(self):
        out = rules.improve_summary(resume())
        assert 35 <= len(out.split()) <= 110
        assert out.startswith("Point 0: delivered platform work")

    def test_a_missing_summary_is_written_as_one_paragraph(self):
        data = resume(summary="")
        data["experience"][1]["bullets"] = ["Reduced AWS cost by 30% with rightsizing"]
        out = rules.improve_summary(data)
        assert 35 <= len(out.split()) <= 110
        assert out.startswith("Senior DevOps Engineer with")
        assert "across Kyndryl and IBM" in out and "Key achievement: reduced AWS cost by 30%" in out
        assert "\n" not in out


class TestSkillsAndSpelling:
    def test_plural_misspellings_are_found_and_fixed(self):
        assert rules.fix_typos("Across 3 Enviroments and one enviroment") == "Across 3 Environments and one environment"
        assert readiness.typo_list({"summary": "Ran enviroments"}) == ["enviroments"]

    def test_suggestions_start_with_what_the_resume_already_names(self):
        data = resume(skills=["Jenkins"])
        assert rules.suggest_skills(data)[:2] == rules.mentioned_skills(data)[:2]
        assert "Prometheus" in rules.mentioned_skills(data) and "Jenkins" not in rules.mentioned_skills(data)

    def test_fixing_tops_up_skills_only_from_the_resume(self):
        data = resume(skills=["Jenkins"])
        out = ai.improve("fix_all", data, None)["after"]
        added = out["skills"][1:]
        assert added and set(added) <= set(rules.mentioned_skills(data))
