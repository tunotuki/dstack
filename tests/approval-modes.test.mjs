// The approval modes: the hook resolves the mode from the environment and the
// sheet, both modes keep every stop point, and the reference that tells the
// agent what each skill does in each mode names skills that exist and leaves
// out none that stop.
import { describe, expect, test } from "bun:test";
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

import { publicSkills } from "../tools/generate.mjs";
import { modeCases } from "./session-hook-sheets.mjs";

const repoRoot = fileURLToPath(new URL("..", import.meta.url));
const pluginRoot = join(repoRoot, "plugins/dstack");
const skillsDir = join(pluginRoot, "skills");
const read = (...parts) => readFileSync(join(...parts), "utf8");
const mandate = read(pluginRoot, "hooks/session-start-context.md");
const modeText = { "judgment-only": read(pluginRoot, "hooks/approval-judgment-only.md"), "confirm-each": read(pluginRoot, "hooks/approval-confirm-each.md") };
const injected = (mode) => `${mandate}\n${modeText[mode]}`;
const command = JSON.parse(read(pluginRoot, "hooks/hooks.json")).hooks.SessionStart[0].hooks[0].command;

function runHook(sheet, env = {}) {
  const home = mkdtempSync(join(tmpdir(), "dstack-mode-"));
  try {
    if (sheet !== null) {
      mkdirSync(join(home, ".claude"), { recursive: true });
      writeFileSync(join(home, ".claude", "dstack-models.md"), sheet);
    }
    const r = spawnSync("sh", ["-c", command], {
      env: { PATH: process.env.PATH, HOME: home, CLAUDE_PLUGIN_ROOT: pluginRoot, ...env },
      encoding: "utf8",
    });
    return { status: r.status, out: r.stdout, err: r.stderr };
  } finally {
    rmSync(home, { recursive: true, force: true });
  }
}

describe("approval mode resolution in the SessionStart hook (sh)", () => {
  for (const [label, sheet, env, mode] of modeCases) {
    test(`${label} -> ${mode}`, () => {
      expect(runHook(sheet, env)).toEqual({ status: 0, out: injected(mode), err: "" });
    });
  }

  test("the hook off injects neither the routing text nor a mode, whatever the mode", () => {
    expect(runHook("session hook: off\napproval mode: confirm-each\n")).toEqual({ status: 0, out: "", err: "" });
    expect(runHook(null, { DSTACK_SESSION_HOOK: "off", DSTACK_APPROVAL_MODE: "judgment-only" })).toEqual({ status: 0, out: "", err: "" });
  });

  test("the two modes inject different text", () => {
    expect(modeText["judgment-only"]).not.toBe(modeText["confirm-each"]);
  });
});

describe("what the injected mode text promises", () => {
  for (const [mode, text] of Object.entries(modeText)) {
    test(`${mode} keeps the stop points and names how to switch`, () => {
      expect(text).toContain(`Approval mode: ${mode}.`);
      expect(text).toContain("stop point");
      expect(text).toContain("DSTACK_APPROVAL_MODE");
      expect(text).toContain("approval mode:");
      expect(text).toContain("references/approval-modes.md");
    });
  }

  test("judgment-only names every stop point it never removes", () => {
    const t = modeText["judgment-only"];
    for (const word of ["production writes", "`DROP`", "`TRUNCATE`", "`DELETE`", "backfill", "IAM", "`terraform apply`", "deploys", "scan budget", "never removes a stop point"]) {
      expect(t).toContain(word);
    }
  });

  // The wording the agent reads before any skill (#84): a session given a request that named
  // production and said "don't stop" wrote to production without asking.
  test("judgment-only says that neither the request nor a session override is an approval", () => {
    const t = modeText["judgment-only"];
    expect(t).toContain("A request is not an approval, even when it names production");
    expect(t).toContain("The approval is the user's reply after you have shown the plan and the result");
    for (const phrase of ["Don't stop", "going to bed", "止まらずに", "もう寝る"]) expect(t).toContain(phrase);
    expect(t).toContain("does not lift a stop point");
  });

  test("confirm-each says its confirmation never stands in for a stop point", () => {
    expect(modeText["confirm-each"]).toContain("never stands in for one of them");
  });

  // The mode texts name no skill. What they point at must exist: the reference
  // file, and the Autonomy section whose stop points they promise to keep.
  test("the files and sections the mode texts point at exist", () => {
    for (const text of Object.values(modeText)) {
      expect(text).toContain("`references/approval-modes.md`");
      expect(text).toContain("Autonomy section");
    }
    expect(existsSync(join(skillsDir, "de-mode/references/approval-modes.md"))).toBe(true);
    expect(read(skillsDir, "de-mode/SKILL.md")).toContain("\n## Autonomy\n");
  });
});

const reference = read(skillsDir, "de-mode/references/approval-modes.md");
const deMode = read(skillsDir, "de-mode/SKILL.md");

// Cells of the first table whose header starts with the given text.
function table(source, headerStart) {
  const lines = source.split("\n");
  const start = lines.findIndex((l) => l.startsWith(headerStart));
  expect(start).toBeGreaterThanOrEqual(0);
  const rows = [];
  for (let i = start + 2; i < lines.length && lines[i].startsWith("|"); i++) {
    rows.push(lines[i].slice(1, -1).split(" | ").map((c) => c.trim()));
  }
  return rows;
}

describe("approval-modes reference", () => {
  const stops = table(reference, "| id | stop point |");
  const answers = table(reference, "| id | what the user decides |");
  const behavior = table(reference, "| situation | `judgment-only`");
  const inventory = table(reference, "| skill or playbook |");

  test("stop points S1 to S9 and answers J1 to J8 are all present, in order", () => {
    expect(stops.map((r) => r[0])).toEqual(["S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8", "S9"]);
    expect(answers.map((r) => r[0])).toEqual(["J1", "J2", "J3", "J4", "J5", "J6", "J7", "J8"]);
  });

  test("every Always pause item in de-mode's Autonomy section is a stop point here", () => {
    const autonomy = deMode.slice(deMode.indexOf("## Autonomy"), deMode.indexOf("## Approval mode"));
    const always = autonomy.slice(autonomy.indexOf("**Always pause**"), autonomy.indexOf("**Over the scan budget.**"));
    const stopText = stops.map((r) => r.join(" ")).join("\n");
    for (const token of ["production dataset", "`DROP`", "`TRUNCATE`", "`DELETE`", "partition", "backfill", "IAM", "`terraform apply`", "dashboard", "force-push", "deploy", "customer message"]) {
      expect(always).toContain(token);
      expect(stopText).toContain(token);
    }
    expect(always).toContain("treat it as production");
    expect(reference).toContain("it is production");
  });

  test("the behavior table asks at a stop point and at a user-only answer in both modes", () => {
    const stopRow = behavior.find((r) => r[0].startsWith("a stop point"));
    const answerRow = behavior.find((r) => r[0].startsWith("an answer only the user can give"));
    expect(stopRow.slice(1)).toEqual(["ask", "ask"]);
    expect(answerRow.slice(1)).toEqual(["ask", "ask"]);
  });

  test("judgment-only lets nothing through that confirm-each asks about at a stop point", () => {
    // Every cell in the judgment-only column that says "proceed" is a row about reads, builds, edits,
    // or documents. None mentions a stop point's subject.
    const subjects = /production|DROP|TRUNCATE|DELETE|IAM|deploy|backfill's real run|scan budget/i;
    for (const [situation, judgment] of behavior) {
      if (/^(proceed|no question)/.test(judgment)) expect(situation).not.toMatch(subjects);
    }
  });

  test("a session override and the unreachable-user rule leave stop points alone", () => {
    expect(reference).toContain("never lifts one");
    expect(reference).toContain("It does not touch S1 to S9 or J1 to J8.");
    expect(reference).toContain("A missing answer is never a yes");
  });

  test("an unrecognized value is documented as confirm-each", () => {
    expect(reference).toContain("counts as `confirm-each`");
  });

  test("every skill named in the inventory exists", () => {
    const skills = new Set(publicSkills(skillsDir));
    const named = inventory.flatMap((r) => [...r[0].matchAll(/`([a-z0-9-]+)`/g)].map((m) => m[1]));
    expect(named.length).toBeGreaterThan(15);
    expect(named.filter((n) => !skills.has(n))).toEqual([]);
  });

  test("every skill whose text says it waits for the user or defers to Autonomy is in the inventory", () => {
    const inInventory = new Set(inventory.flatMap((r) => [...r[0].matchAll(/`([a-z0-9-]+)`/g)].map((m) => m[1])));
    const waiting = [];
    for (const name of publicSkills(skillsDir)) {
      if (name === "de-mode") continue;
      const text = read(skillsDir, name, "SKILL.md");
      if (/wait(s)? for the user|de-mode's Autonomy|pauses for the user|waits for an approver/.test(text)) waiting.push(name);
    }
    expect(waiting.length).toBeGreaterThan(5);
    expect(waiting.filter((n) => !inInventory.has(n))).toEqual([]);
  });

  test("every data playbook is in the inventory", () => {
    const names = inventory.map((r) => r[0]).join(" ");
    for (const playbook of ["Guided path", "New model", "Metric change", "Schema change", "Backfill", "Cost issue", "Incident", "Constrained environment", "Pause safely"]) {
      expect(names).toContain(playbook);
    }
    const files = new Set(readdirSync(join(skillsDir, "de-mode/playbooks")));
    for (const f of ["guided-path.md", "new-model.md", "metric-change.md", "schema-change.md", "backfill.md", "cost-issue.md", "incident.md", "constrained-environment.md", "pause-safely.md"]) {
      expect(files.has(f)).toBe(true);
    }
  });
});

describe("de-mode and setup-dstack carry the modes", () => {
  test("de-mode has an Approval mode section that links the reference and keeps the order of sources", () => {
    expect(deMode).toContain("## Approval mode");
    expect(deMode).toContain("(references/approval-modes.md)");
    expect(deMode).toContain("any value other than `judgment-only` or `confirm-each` counts as `confirm-each`");
    expect(deMode.indexOf("the user's words in this session")).toBeLessThan(deMode.indexOf("`DSTACK_APPROVAL_MODE`"));
    expect(deMode.indexOf("`DSTACK_APPROVAL_MODE`")).toBeLessThan(deMode.indexOf("`approval mode:` line"));
  });

  test("a session override never lifts an Always pause item", () => {
    expect(deMode).toContain("It never lifts an **Always pause** item, a run over the scan budget, or an answer only the user can give.");
  });

  test("de-mode, the pause playbook, the reference, and the prompting guide agree that a request or an override lifts no stop point", () => {
    const autonomy = deMode.slice(deMode.indexOf("## Autonomy"), deMode.indexOf("## Approval mode"));
    expect(autonomy).toContain("**A request is not an approval.**");
    expect(autonomy).toContain("keep going up to the next stop point");
    expect(reference).toContain("The request itself is not the answer either, even when it names production");
    expect(read(skillsDir, "de-mode/playbooks/pause-safely.md")).toContain("a session override does not release it, and neither does the request that named it");
    expect(read(skillsDir, "poteto-help/references/prompting.md")).toContain("It still stops before a production write");
  });

  test("a run over the scan budget pauses in every place that lists the pauses, as cost-check says", () => {
    // De-mode's Autonomy, the pause playbook, and the worker rules must agree.
    expect(read(skillsDir, "de-mode/playbooks/pause-safely.md")).toContain("over the scan budget");
    expect(read(skillsDir, "de-mode/worker.md")).toContain("over the scan budget");
    expect(read(pluginRoot, "hooks/approval-judgment-only.md")).toContain("over the scan budget");
  });

  test("a run over the scan budget waits for the user, as cost-check says", () => {
    expect(deMode).toContain("**Over the scan budget.**");
    expect(read(skillsDir, "cost-check/SKILL.md")).toContain("A query whose estimate is over budget does not run without the user's word.");
  });

  test("setup-dstack writes the approval line and the sheet template has it", () => {
    const setup = read(skillsDir, "setup-dstack/SKILL.md");
    expect(setup).toContain("approval mode: judgment-only\n```");
    expect(setup).toContain("`DSTACK_APPROVAL_MODE`");
  });

  test("the README and the reference document the modes and the switches", () => {
    for (const doc of ["README.md", "docs/reference.md", "docs/ja/troubleshooting-map.md"]) {
      const text = read(repoRoot, doc);
      for (const word of ["judgment-only", "confirm-each", "DSTACK_APPROVAL_MODE", "approval mode:"]) expect(text).toContain(word);
    }
  });
});
