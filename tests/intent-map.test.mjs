// The plain-words entry: the map from everyday situations to skills names only
// things that exist, covers every skill the README tells people to call, and
// agrees with the Japanese reverse lookup people read.
import { describe, expect, test } from "bun:test";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

import { publicSkills } from "../tools/generate.mjs";

const repoRoot = fileURLToPath(new URL("..", import.meta.url));
const skillsDir = join(repoRoot, "plugins/dstack/skills");
const read = (...parts) => readFileSync(join(...parts), "utf8");
const map = read(skillsDir, "de-mode/references/intent-map.md");
const ja = read(repoRoot, "docs/ja/troubleshooting-map.md");
const readme = read(repoRoot, "README.md");
const mandate = read(repoRoot, "plugins/dstack/hooks/session-start-context.md");
const deMode = read(skillsDir, "de-mode/SKILL.md");

const hasJapanese = (s) => /[\u3040-\u30ff\u4e00-\u9fff]/.test(s);
const tokens = (s) => [...s.matchAll(/`([a-z][a-z0-9-]*)`/g)].map((m) => m[1]);
const kebab = (s) => s.toLowerCase().replaceAll(" ", "-");

function rows(source, headerStart) {
  const lines = source.split("\n");
  const start = lines.findIndex((l) => l.startsWith(headerStart));
  expect(start).toBeGreaterThanOrEqual(0);
  const out = [];
  for (let i = start + 2; i < lines.length && lines[i].startsWith("|"); i++) out.push(lines[i].slice(1, -1).split(" | ").map((c) => c.trim()));
  return out;
}

const mapRows = rows(map, "| situation (English)");
const jaRows = rows(ja, "| こう言う");
const skills = new Set(publicSkills(skillsDir));
// The sql-reviewer is an agent, not a skill.
const routable = new Set([...skills, "sql-reviewer"]);

describe("intent map", () => {
  test("has a row for each kind of everyday situation, English and Japanese", () => {
    expect(mapRows.length).toBeGreaterThanOrEqual(25);
    for (const [en, jp, route] of mapRows) {
      expect(en.length).toBeGreaterThan(10);
      expect(hasJapanese(en)).toBe(false);
      expect(hasJapanese(jp)).toBe(true);
      expect(route.length).toBeGreaterThan(0);
    }
  });

  test("every skill it routes to exists, and every playbook has a file", () => {
    const named = mapRows.flatMap((r) => tokens(r[2]));
    expect(named.filter((n) => !routable.has(n))).toEqual([]);
    const playbooks = mapRows.flatMap((r) => [...r[2].matchAll(/\*\*([A-Z][A-Za-z ]+)\*\*/g)].map((m) => m[1]));
    expect(playbooks.length).toBeGreaterThan(8);
    for (const p of playbooks) {
      const file = join(skillsDir, "de-mode/playbooks", `${kebab(p)}.md`);
      const skill = join(skillsDir, kebab(p), "SKILL.md");
      expect(existsSync(file) || existsSync(skill)).toBe(true);
    }
  });

  test("every skill the README tells a person to call is reachable from a plain-words row", () => {
    const called = [...readme.matchAll(/`\/dstack:([a-z0-9-]+)/g)].map((m) => m[1]).filter((n) => n !== "de-mode" && n !== "setup-dstack");
    const inMap = new Set(mapRows.flatMap((r) => tokens(r[2])));
    expect(called.length).toBeGreaterThan(10);
    expect(called.filter((n) => !inMap.has(n))).toEqual([]);
  });

  test("setup-dstack is reachable, for changing how often dstack asks", () => {
    expect(mapRows.some((r) => tokens(r[2]).includes("setup-dstack") && r[0].includes("how often it asks"))).toBe(true);
  });

  test("no row asks the user to choose a skill", () => {
    expect(map).toContain("The user never has to name one, and you never ask them to choose.");
  });
});

describe("Japanese troubleshooting map", () => {
  test("every row has everyday Japanese and names a route", () => {
    expect(jaRows.length).toBe(mapRows.length);
    for (const [say, does, ref] of jaRows) {
      expect(hasJapanese(say)).toBe(true);
      expect(hasJapanese(does)).toBe(true);
      expect(ref.length).toBeGreaterThan(0);
    }
  });

  test("names the same skills as the English map", () => {
    const a = new Set(mapRows.flatMap((r) => tokens(r[2])));
    const b = new Set(jaRows.flatMap((r) => tokens(r[2])));
    expect([...a].filter((n) => !b.has(n))).toEqual([]);
    expect([...b].filter((n) => !a.has(n))).toEqual([]);
  });

  test("each Japanese row names the same skills and playbooks as the English row at its line", () => {
    const names = (route) => [...tokens(route), ...[...route.matchAll(/\*\*([A-Z][A-Za-z ]+)\*\*/g)].map((m) => m[1])].sort();
    const jaNames = (route) => [...tokens(route), ...["Incident", "New model", "Metric change", "Schema change", "Backfill", "Cost issue", "Constrained environment", "Guided path", "Babysit"].filter((p) => route.includes(p))].sort();
    mapRows.forEach((r, i) => expect(jaNames(jaRows[i][2])).toEqual(names(r[2])));
  });

  test("names the same playbooks as the English map", () => {
    const playbooks = mapRows.flatMap((r) => [...r[2].matchAll(/\*\*([A-Z][A-Za-z ]+)\*\*/g)].map((m) => m[1]));
    const jaRefs = jaRows.map((r) => r[2]).join("\n");
    expect(playbooks.filter((p) => !jaRefs.includes(p))).toEqual([]);
  });

  test("the README links it", () => {
    expect(readme).toContain("docs/ja/troubleshooting-map.md");
  });
});

describe("entry points use the map", () => {
  test("the session-start text sends every kind of data request to de-mode, not only the six listed kinds, and draws the small-task line", () => {
    for (const word of ["table, mart, report, source, load, pipeline, schedule, or hand-over document", "is not a small task, even when it is one short sentence", "The line between the two is the request, not its length."]) {
      expect(mandate).toContain(word);
    }
    expect(mandate).toContain("I need a table of X");
    expect(deMode.slice(0, deMode.indexOf("# DE mode"))).toContain("plain words in any language");
  });

  test("the session-start text takes everyday words as the request and never asks for a skill name", () => {
    expect(mandate).toContain("The user does not have to name a skill.");
    expect(mandate).toContain("Never ask the user to pick or name a skill.");
  });

  test("de-mode links the map and keeps the closing Used line and the principle rule", () => {
    expect(deMode).toContain("## Plain words in, the right skill out");
    expect(deMode).toContain("(references/intent-map.md)");
    expect(deMode).toContain("one closing `Used:` line");
    expect(deMode).toContain("The principles you applied are still named in the reply");
  });

  test("the README opens with what to say, before the skill table", () => {
    expect(readme.indexOf("Tell Claude what you want")).toBeGreaterThan(0);
    expect(readme.indexOf("Tell Claude what you want")).toBeLessThan(readme.indexOf("| when | call |"));
    expect(readme.indexOf("## Skills, by situation")).toBeLessThan(readme.indexOf("| when | call |"));
    expect(readme.indexOf("## Install")).toBeLessThan(readme.indexOf("## Skills, by situation"));
  });
});
