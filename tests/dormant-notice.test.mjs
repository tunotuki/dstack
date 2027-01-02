// dstack is dormant: data work moved to de-stack. A reader who opens any of
// these files must learn that before anything else.
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const repoRoot = fileURLToPath(new URL("..", import.meta.url));
const top = (file) => readFileSync(join(repoRoot, file), "utf8").split("\n").slice(0, 8).join("\n");

describe("the dormant notice", () => {
  for (const [file, word] of [
    ["README.md", "dormant"],
    ["README.md", "休止"],
    ["plugins/dstack/README.md", "dormant"],
    ["CONTRIBUTING.md", "dormant"],
    ["docs/ja/troubleshooting-map.md", "休止"],
  ]) {
    test(`${file} opens with it (${word}) and links de-stack`, () => {
      expect(top(file)).toContain(word);
      expect(top(file)).toContain("https://github.com/tunotuki/de-stack");
    });
  }
  test("the README links the steps for moving", () => {
    expect(top("README.md")).toContain("https://github.com/tunotuki/de-stack/blob/main/docs/extraction.md#moving-from-dstack");
  });
  test("CONTRIBUTING says where a data fix goes", () => {
    expect(top("CONTRIBUTING.md")).toContain("The data skills are frozen: send a fix or an idea for them to [de-stack](https://github.com/tunotuki/de-stack).");
  });
  test("the Japanese map promises the same words only for data work", () => {
    expect(top("docs/ja/troubleshooting-map.md")).toContain("データの仕事は、同じ言い方で頼めます。");
    expect(top("docs/ja/troubleshooting-map.md")).toContain("コードの説明や CI の修正など、データ以外の手順は移していません。");
  });
  for (const form of ["bug_report.yml", "feature_request.yml"]) {
    test(`${form} says so before the first field, and promises no fix`, () => {
      const text = readFileSync(join(repoRoot, ".github/ISSUE_TEMPLATE", form), "utf8");
      const intro = text.slice(0, text.indexOf("    id: "));
      expect(intro).toContain("dstack is dormant since 2027-01-02 and gets no updates.");
      expect(intro).toContain("https://github.com/tunotuki/de-stack/issues");
      expect(text).not.toContain("receives fixes");
    });
  }
  test("CONTRIBUTING does not promise a fix for a reported bug", () => {
    expect(readFileSync(join(repoRoot, "CONTRIBUTING.md"), "utf8")).not.toContain("receives fixes");
  });
});
