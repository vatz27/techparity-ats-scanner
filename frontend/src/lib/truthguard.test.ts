import { describe, expect, it } from "vitest";

import { listedAfterNo, removeSkillEdit } from "./truthguard";
import type { CredibilityFlag } from "./types";

const flag = (term: string, line = 0, kind: CredibilityFlag["kind"] = "unsupported_claim"): CredibilityFlag => ({
  kind,
  requirement_id: "R1",
  term,
  line,
  message: "",
  fix: "",
});

const cut = (line: string, term = "Kubernetes") => removeSkillEdit(flag(term), [line])?.text;

describe("removeSkillEdit", () => {
  it("cuts the skill from a skills list and tidies the separators", () => {
    expect(cut("Kubernetes, Terraform, Python")).toBe("Terraform, Python");
    expect(cut("Terraform, kubernetes, Python")).toBe("Terraform, Python");
    expect(cut("Terraform, Python, Kubernetes")).toBe("Terraform, Python");
    expect(cut("Skills: Kubernetes, Terraform")).toBe("Skills: Terraform");
    expect(cut("- Kubernetes, Terraform")).toBe("- Terraform");
    expect(cut("• Kubernetes | Terraform")).toBe("• Terraform");
    expect(cut("Docker/Kubernetes/Helm")).toBe("Docker/Helm");
    expect(cut("Containers (Kubernetes, EKS)")).toBe("Containers (EKS)");
    expect(cut("Containers (Kubernetes)")).toBe("Containers");
  });

  it("deletes a line that held only the skill", () => {
    expect(cut("Kubernetes")).toBe("");
    expect(cut("  - Kubernetes ")).toBe("");
  });

  it("is a replace_line edit naming the line's current text", () => {
    expect(removeSkillEdit(flag("Kubernetes", 1), ["Name", "Kubernetes, Terraform"])).toEqual({
      type: "replace_line",
      line: 1,
      old: "Kubernetes, Terraform",
      text: "Terraform",
      requirement_id: "R1",
    });
  });

  it("matches whole terms the way the API does", () => {
    expect(cut("JavaScript, Java", "Java")).toBe("JavaScript");
    expect(cut("go, Go", "Go")).toBe("go");
    expect(cut("C++, C#", "C#")).toBe("C++");
  });

  it("offers nothing when the line doesn't name the term or the flag is another kind", () => {
    expect(cut("Google Analytics 4", "GA4")).toBeUndefined();
    expect(removeSkillEdit(flag("Kubernetes", 3), ["Kubernetes"])).toBeNull();
    expect(removeSkillEdit(flag("Kubernetes", 0, "repetition"), ["Kubernetes"])).toBeNull();
  });
});

describe("listedAfterNo", () => {
  it("is the skills answered No that a line still lists, with the edit that removes each", () => {
    const flags = [flag("Kubernetes", 0), { ...flag("Kafka", 1), requirement_id: "R2" }, { ...flag("Go", 2), requirement_id: "R3" }];
    const lines = ["Kubernetes, Terraform", "Kafka", "Golang"];
    const listed = listedAfterNo(flags, new Set(["R1", "R2", "R3"]), lines);
    expect(listed.map(({ flag, edit }) => [flag.term, edit.text])).toEqual([
      ["Kubernetes", "Terraform"],
      ["Kafka", ""],
    ]);
    expect(listedAfterNo(flags, new Set(), lines)).toEqual([]);
  });
});
