import { describe, expect, it } from "vitest";

import { listItems } from "@/components/resume/fields";

import { inlineHtml, isStrong, levelsOf, localAts, primaryLevel, richLines, sampleData } from "./resumeData";
import { resumeDocx, resumeDocxName } from "./resumeExport";

describe("rich text in the builder", () => {
  it("keeps bold, italic and underline, escapes everything else and closes what's left open", () => {
    expect(inlineHtml("Cut <b>cost</b> by 30% & more")).toBe("Cut <b>cost</b> by 30% &amp; more");
    expect(inlineHtml('<img src=x onerror="alert(1)"><script>x</script>Led <i>team')).toBe("xLed <i>team</i>");
    expect(inlineHtml("a </b> b")).toBe("a b");
    expect(inlineHtml("<p>One</p><p>Two</p>")).toBe("One Two");
  });

  it("reads the editor's bullets back as lines, formatting kept", () => {
    expect(listItems("<ul><li>Built <b>X</b></li><li> </li><li>Ran Y</li></ul>")).toEqual(["Built <b>X</b>", "Ran Y"]);
    expect(listItems("Built X<br>Ran Y")).toEqual(["Built X", "Ran Y"]);
    expect(richLines(["<b></b>", " Led A "])).toEqual(["Led A"]);
  });
});

describe("career level", () => {
  it("stores several levels in one string and uses the most senior", () => {
    expect(levelsOf("Experienced, Manager, Nonsense")).toEqual(["Experienced", "Manager"]);
    expect(primaryLevel("Fresher, Experienced")).toBe("Experienced");
    expect(primaryLevel("")).toBe("");
  });
});

describe("readiness in the browser matches the API", () => {
  it("counts any past-tense action verb, skips label lines and counts [placeholders] as numbers to fill", () => {
    expect(isStrong("Monitored 40 clusters")).toBe(true);
    expect(isStrong("Worked on the portal")).toBe(false);
    const d = sampleData();
    d.experience = [
      { ...d.experience[0]!, bullets: ["Client: Acme | Chennai", "Monitored clusters, improving uptime by [X%]", "Built 3 APIs", "Troubleshot outages in 2 regions"] },
    ];
    const report = localAts(d);
    const check = (id: string) => report.checks.find((c) => c.id === id)!;
    expect(report.stats.bullets).toBe(3);
    expect(check("verbs").ok).toBe(true);
    expect(check("bullets_count").ok).toBe(true);
    expect(check("quantified").label).toContain("fill in the 1 [placeholder] with your real numbers");
  });
});

describe("Download Word", () => {
  it("makes a .docx named after the person", () => {
    const d = sampleData();
    const bytes = resumeDocx(d);
    expect([...bytes.slice(0, 2)]).toEqual([0x50, 0x4b]); // a zip, as every .docx is
    expect(resumeDocxName({ ...d, personal: { ...d.personal, name: 'A/B "C"' } })).toBe("AB C - Resume.docx");
  });
});
