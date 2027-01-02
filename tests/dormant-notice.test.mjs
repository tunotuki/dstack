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
    expect(top("CONTRIBUTING.md")).toContain("The data skills are frozen");
  });
});
