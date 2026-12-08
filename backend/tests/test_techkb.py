"""Tech KB, O*NET supplement and glossary knowledge: aliases, parity links, families and look-alikes."""

from datetime import date

import pytest

from app.engine import onet, techkb
from app.engine.scan import find_terms
from app.engine.semantic.engine import semantic_scan
from app.engine.semantic.glossary import expand, meaning
from app.engine.semantic.parse import parse_jd

TODAY = date(2026, 11, 28)


def rows(jd_lines: str, line: str) -> dict[str, str]:
    resume = f"Jane Roe\nEXPERIENCE\nEngineer, Acme (Jan 2020 - Present)\n- {line}\n"
    metrics = semantic_scan(f"Engineer\nRequirements\n{jd_lines}\n", resume, today=TODAY)
    return {b["terms"][0]["name"]: b["ai_status"] for b in metrics["bullets"]}


def status(label: str, line: str) -> str:
    return rows(f"- {label}", line)[label]


class TestValidation:
    def test_kb_is_valid(self):
        techkb._validate()

    def test_a_shared_spelling_must_be_the_earlier_terms_name(self, monkeypatch):
        tool = techkb._t("tool", "Tool", techkb.QUALITY)
        practice = techkb._t("practice", "Practice", techkb.QUALITY, aliases=["Tool"])
        monkeypatch.setattr(techkb, "TERMS", [tool, practice])
        techkb._validate_shared_spellings()
        monkeypatch.setattr(techkb, "TERMS", [practice, tool])
        with pytest.raises(ValueError, match="only a name may reappear"):
            techkb._validate_shared_spellings()


class TestAliases:
    @pytest.mark.parametrize(
        ("text", "term_id"),
        [
            ("Built TF modules for VPC", "terraform"),
            ("GHA workflows for every repo", "githubactions"),
            ("Modelled tables in Dynamo", "dynamodb"),
            ("Amazon Elastic Compute Cloud fleets", "ec2"),
            ("Simple Storage Service lifecycle rules", "s3"),
            ("Ran Aurora PostgreSQL clusters", "rds"),
            ("Ingested events from Amazon MSK", "kafka"),
            ("Built 60 ADF pipelines", "adf"),
            ("PBI datasets for finance", "powerbi"),
            ("Managed users and groups in AD", "activedirectory"),
            ("Firmware for a Cortex-M4 board", "armcortex"),
            ("BLE sensors for wearables", "ble"),
            ("Web app testing with Burp Pro", "burpsuite"),
            ("Prom alert rules", "prometheus"),
            ("Async services on Tokio", "tokio"),
            ("Daily QC with Levey-Jennings charts", "leveyjennings"),
            ("Filed GSTR-1 and GSTR-3B every month", "gst"),
            ("Prepared bar bending schedules", "bbs"),
            ("GA4 conversion events", "googleanalytics"),
            ("Ran Google Ads accounts", "ppc"),
            ("Tickets in JSM", "jsm"),
            ("SAP FI/CO consultant", "sapfico"),
        ],
    )
    def test_alias_finds_its_term(self, text, term_id):
        assert term_id in find_terms(text)

    def test_bed_is_not_a_qualification(self):
        """No "B.Ed" spelling: with optional separators it would read "30-bed ICU" as the degree."""
        assert not {"bscmlt", "dmlt"} & find_terms("Managed a 30-bed ICU").keys()

    @pytest.mark.parametrize(("label", "line"), [("Terraform", "TF modules for VPC"), ("Kafka", "Amazon MSK streams")])
    def test_alias_is_met(self, label, line):
        assert status(label, line) == "met"


class TestNamedToolsInsideBroaderTerms:
    @pytest.mark.parametrize(
        ("label", "line"),
        [
            ("Observability", "Datadog monitors for every service"),
            ("End-to-end testing", "Cypress suites on every pull request"),
            ("AWS", "Fleets on EC2"),
            ("SQL Server", "Ran Azure SQL for reporting"),
            ("Power Platform", "Dashboards in Power BI"),
            ("SSO", "Managed Active Directory for 2,000 users"),
        ],
    )
    def test_broader_term_is_met_by_the_tool(self, label, line):
        assert status(label, line) == "met"

    def test_each_tool_on_a_line_is_its_own_requirement(self):
        labels = [r.label for r in parse_jd("QA\nRequirements\n- Cypress and Playwright\n").requirements]
        assert labels == ["Cypress", "Playwright"]

    def test_tools_named_in_a_jd_become_requirements(self):
        jd = (
            "Engineer\nRequirements\n- Storybook, Postman, JMeter and Cypress\n- pandas, A/B testing, Excel\n"
            "- Prometheus and Grafana, Bash\n- dbt and Firebase\n- Android, React Native and Jetpack Compose\n"
        )
        labels = {r.label for r in parse_jd(jd).requirements}
        assert labels >= {
            "Storybook",
            "Postman",
            "JMeter",
            "Cypress",
            "pandas",
            "A/B testing",
            "Excel",
            "Prometheus",
            "Grafana",
            "Bash",
            "dbt",
            "Firebase",
            "Android",
            "React Native",
            "Jetpack Compose",
        }


class TestEquivalents:
    @pytest.mark.parametrize(
        ("label", "line"),
        [
            ("Jenkins", "Pipelines in Azure DevOps"),
            ("AWS CDK", "Stacks deployed with the Serverless Framework"),
            ("EC2", "Workloads on Azure VMs"),
            ("RDS", "Databases on Azure SQL"),
            ("Kubeflow", "Training flows in Metaflow"),
            ("LangChain", "RAG pipelines in LlamaIndex"),
            ("JMeter", "Gatling simulations for 25 APIs"),
            ("Dynatrace", "New Relic APM traces"),
            ("FreeRTOS", "Firmware on Zephyr"),
            ("RMAN", "Backups with pgBackRest"),
            ("ServiceNow", "Tickets in Jira Service Management"),
            ("SAP Ariba", "Sourcing events in Coupa"),
            ("CPA", "ACCA member since 2024"),
            ("DMLT", "B.Sc. Medical Laboratory Technology graduate"),
        ],
    )
    def test_equivalent(self, label, line):
        assert status(label, line) == "equivalent"

    @pytest.mark.parametrize(
        ("label", "line"),
        [
            ("Prometheus", "Datadog monitors and dashboards"),
            ("Snowflake", "Redshift warehouse with star schemas"),
            ("Artifactory", "Packages published to Azure Artifacts"),
        ],
    )
    def test_a_different_product_is_an_equivalent_not_a_match(self, label, line):
        assert status(label, line) == "equivalent"

    @pytest.mark.parametrize(
        ("label", "line"),
        [
            ("React Native", "Shipped 3 apps in Flutter"),
            ("GraphQL", "Designed REST APIs for 12 services"),
            ("Oracle Database", "Tuned Postgres for reporting"),
            ("iOS", "Shipped Android apps"),
        ],
    )
    def test_same_family_is_only_partial(self, label, line):
        assert status(label, line) == "partial"

    def test_recording_iqc_is_only_partial_for_levey_jennings(self):
        assert status("Levey-Jennings charts", "Record daily IQC on the analysers") == "partial"

    def test_vba_is_not_python(self):
        assert status("Python", "Excel macros in VBA") != "equivalent"


class TestImplies:
    def test_implied_terms(self):
        assert techkb.implied({"sapfico", "dotnet"}) == {"sapfico", "sap", "dotnet", "csharp"}
        assert techkb.implied({"python"}) == {"python"}


class TestOnetSupplement:
    def found(self, text: str) -> list[str]:
        return [spelling for _, spelling, _ in onet.find_tools(text)]

    def test_missing_and_vendor_listed_tools(self):
        text = "Tally ERP 9, Zoho Books, Excel, SuccessFactors, Lever, Siemens S7, Allen-Bradley, CorelDRAW, Opera PMS"
        assert self.found(text) == [
            "Tally ERP 9",
            "Zoho Books",
            "Excel",
            "SuccessFactors",
            "Lever",
            "Siemens S7",
            "Allen-Bradley",
            "CorelDRAW",
            "Opera PMS",
        ]

    @pytest.mark.parametrize(
        "text",
        ["Greenhouse gas reporting", "Filed in Lever arch files", "Maintained books of accounts", "Accounts payable"],
    )
    def test_ordinary_words_are_not_tools(self, text):
        assert self.found(text) == []

    @pytest.mark.parametrize(
        ("label", "line"),
        [
            ("Greenhouse", "Managed pipelines in Lever"),
            ("Tally", "Books of accounts in Zoho Books"),
            ("Siemens PLC", "Troubleshot Allen-Bradley PLCs"),
            ("Illustrator", "Brand artwork in CorelDRAW"),
            ("Opera PMS", "Front office on Fidelio"),
            ("Workday", "HR records in SuccessFactors"),
        ],
    )
    def test_same_category_tool_is_equivalent(self, label, line):
        assert status(label, line) == "equivalent"


class TestGlossary:
    def test_new_acronyms(self):
        assert meaning("PPC") == "pay-per-click search advertising"
        assert expand("Daily IQC") == "Daily IQC (internal quality control)"
