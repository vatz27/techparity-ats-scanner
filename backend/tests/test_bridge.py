"""Parity Bridge suggestions and the line edits that apply them."""

import pytest

from app.engine.bridge import bridges
from app.engine.edits import StaleEdit, apply_edits
from app.engine.semantic.engine import semantic_scan
from evals.cases import CASES
from evals.run_eval import unbacked_bridges

DEVOPS_JD = "Platform Engineer\nRequirements\n- Run production workloads on Kubernetes"
DEVOPS_RESUME = "Asha Rao\nPlatform Engineer\nExperience\nAcme Corp, 2019 - 2024\nManaged OpenShift clusters"
CLINICAL_JD = "Clinical Analyst\nRequirements\n- Epic experience"
CLINICAL_RESUME = (
    "Asha Rao\nClinical Analyst\nExperience\nCity Hospital, 2019 - 2024\nConfigured Cerner order sets for 3 wards"
)


def row(**overrides) -> dict:
    return {
        "id": "R1",
        "label": "Kubernetes",
        "keywords": ["Kubernetes", "K8s"],
        "status": "equivalent",
        "literal": None,
        "resume_equivalent": "OpenShift",
        "equivalent_spelling": "OpenShift",
        "equivalence_source": "parity",
        "evidence_line": 0,
        **overrides,
    }


class TestFromTheEngine:
    def test_tech_kb_parity_link(self):
        [bridge] = semantic_scan(DEVOPS_JD, DEVOPS_RESUME)["bridges"]
        assert bridge["line"] == 4
        assert bridge["old"] == "Managed OpenShift clusters"
        assert bridge["new"] == "Managed OpenShift (comparable to Kubernetes) clusters"
        assert bridge["why"] == "OpenShift and Kubernetes do the same job (Tech KB)"
        assert bridge["source"] == "parity"

    def test_shared_onet_category(self):
        [bridge] = semantic_scan(CLINICAL_JD, CLINICAL_RESUME)["bridges"]
        assert bridge["new"] == "Configured Cerner (comparable to Epic) order sets for 3 wards"
        assert bridge["why"] == "Cerner and Epic are both in O*NET category Medical software"
        assert bridge["source"] == "onet_category"

    def test_generic_category_gives_no_bridge(self):
        resume = "Asha Rao\nAnalyst\nExperience\nAcme, 2019 - 2024\nBuilt reports in Microsoft Excel"
        assert semantic_scan("Data Analyst\nRequirements\n- Python", resume)["bridges"] == []

    def test_named_requirement_gives_no_bridge(self):
        resume = DEVOPS_RESUME.replace("OpenShift", "Kubernetes")
        assert semantic_scan(DEVOPS_JD, resume)["bridges"] == []

    def test_rewords_the_role_bullet_not_the_skills_list_above_it(self):
        jd = "Platform Engineer\nRequirements\n- Run production workloads on Kubernetes\n- Terraform"
        resume = (
            "Jane Roe\nSKILLS\nOpenShift, Terraform, Python\nEXPERIENCE\nPlatform Engineer, Acme (2019 - Present)\n"
            "- Managed OpenShift clusters running 40 services\n- Built Terraform modules for 12 teams"
        )
        [bridge] = semantic_scan(jd, resume)["bridges"]
        assert bridge["line"] == 5
        edit = {"type": "replace_line", "line": 5, "old": bridge["old"], "text": bridge["new"]}
        assert semantic_scan(jd, apply_edits(resume, [edit]))["credibility"]["flags"] == []

    def test_sample_resume_wording(self):
        jd = "DevOps Lead\nRequirements\n- CI/CD pipelines\n- AWS\n- OAuth 2.0\n- Kubernetes\n- Terraform"
        resume = (
            "Priya\nEXPERIENCE\nLead, Fabrikam (2020 - Present)\n- Maintained Jenkins jobs for 40 services\n"
            "- Migrated on-prem VMs to Azure\n- Ran containers on OpenShift with ARM templates for setup\n"
            "- Managed Active Directory for 2,000 users"
        )
        found = {b["new"]: b["why"] for b in semantic_scan(jd, resume)["bridges"]}
        assert found == {
            "- Migrated on-prem VMs to Azure (comparable to AWS)": "Azure and AWS do the same job (Tech KB)",
            "- Ran containers on OpenShift (comparable to Kubernetes) with ARM templates for setup": (
                "OpenShift and Kubernetes do the same job (Tech KB)"
            ),
            "- Ran containers on OpenShift with ARM templates (comparable to Terraform) for setup": (
                "ARM templates and Terraform do the same job (Tech KB)"
            ),
            "- Managed Active Directory (comparable to OAuth 2.0) for 2,000 users": (
                "Active Directory (SSO) and OAuth 2.0 do the same job (Tech KB)"
            ),
        }

    @pytest.mark.parametrize("case", CASES, ids=lambda c: c.id)
    def test_every_bridge_rests_on_tech_kb_or_onet(self, case):
        assert unbacked_bridges(semantic_scan(case.jd, case.resume)) == []


class TestBridgeRules:
    lines = ["Managed OpenShift clusters"]

    def test_offered_for_parity(self):
        [bridge] = bridges([row()], self.lines)
        assert bridge["requirement_id"] == "R1"
        assert bridge["new"] == "Managed OpenShift (comparable to Kubernetes) clusters"

    @pytest.mark.parametrize("source", ["meaning", "sibling", None])
    def test_not_offered_for_meaning_or_family_matches(self, source):
        assert bridges([row(equivalence_source=source)], self.lines) == []

    def test_not_offered_when_the_line_already_names_the_term(self):
        assert bridges([row()], ["Managed OpenShift and K8s clusters"]) == []

    def test_not_offered_for_met_or_unlinked_rows(self):
        assert bridges([row(status="met", literal="Kubernetes")], self.lines) == []
        assert bridges([row(evidence_line=None)], self.lines) == []
        assert bridges([row(evidence_line=5)], self.lines) == []

    def test_one_bridge_per_tool_on_a_line(self):
        rows = [row(), row(id="R2", label="Docker", keywords=["Docker"])]
        assert [b["requirement_id"] for b in bridges(rows, self.lines)] == ["R1"]

    def test_two_tools_on_one_line_are_bridged_together(self):
        lines = ["Ran OpenShift with ARM templates"]
        arm = row(id="R2", label="Terraform", keywords=["Terraform"], equivalent_spelling="ARM templates")
        found = bridges([row(), arm], lines)
        assert [b["new"] for b in found] == [
            "Ran OpenShift (comparable to Kubernetes) with ARM templates",
            "Ran OpenShift with ARM templates (comparable to Terraform)",
        ]
        edits = [{"type": "replace_line", "line": 0, "old": lines[0], "text": b["new"]} for b in found]
        assert (
            apply_edits(lines[0], edits)
            == "Ran OpenShift (comparable to Kubernetes) with ARM templates (comparable to Terraform)"
        )

    def test_not_offered_for_an_instance_of_an_umbrella_term(self):
        jenkins = row(label="CI/CD", keywords=["CI/CD"], equivalent_spelling="Jenkins", parity_ids=["cicd", "jenkins"])
        assert bridges([jenkins], ["Maintained Jenkins jobs"]) == []


class TestApplyEdits:
    def test_replaces_only_that_line_and_keeps_line_endings(self):
        text = "Asha\r\nManaged OpenShift clusters\r\nLast line"
        edit = {"line": 1, "old": "Managed OpenShift clusters", "text": "Managed OpenShift (comparable to K8s)"}
        assert apply_edits(text, [edit]) == "Asha\r\nManaged OpenShift (comparable to K8s)\r\nLast line"

    def test_stale_old_text_is_refused(self):
        with pytest.raises(StaleEdit):
            apply_edits("Asha\nRan clusters", [{"line": 1, "old": "Managed clusters", "text": "x"}])

    def test_line_out_of_range_is_refused(self):
        with pytest.raises(StaleEdit):
            apply_edits("Asha", [{"line": 3, "old": "", "text": "x"}])
