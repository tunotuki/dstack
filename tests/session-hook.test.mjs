// The shipped SessionStart command, run for real: the mandate is injected
// unless the model sheet or DSTACK_SESSION_HOOK turns it off.
import { describe, expect, test } from "bun:test";
import { spawnSync } from "node:child_process";
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

import { agentSkills } from "../tools/generate.mjs";
import { SESSION_START_STATUS } from "../tools/runtimes.mjs";
import { sessionHookValues, sheetCases, writeSheet } from "./session-hook-sheets.mjs";

const pluginRoot = fileURLToPath(new URL("../plugins/dstack/", import.meta.url));
const mandate = readFileSync(join(pluginRoot, "hooks/session-start-context.md"), "utf8");
// The hook adds the approval mode after the mandate; judgment-only is the default.
const injected = `${mandate}\n${readFileSync(join(pluginRoot, "hooks/approval-judgment-only.md"), "utf8")}`;
const sessionStart = JSON.parse(readFileSync(join(pluginRoot, "hooks/hooks.json"), "utf8")).hooks.SessionStart[0];
const command = sessionStart.hooks[0].command;

function runHook(sheet, extraEnv = {}, cmd = command) {
  const home = mkdtempSync(join(tmpdir(), "dstack-hook-"));
  if (sheet !== null) {
    const dir = join(home, ".claude");
    mkdirSync(dir, { recursive: true });
    writeSheet(join(dir, "dstack-models.md"), sheet);
  }
  try {
    const r = spawnSync("sh", ["-c", cmd], {
      env: { PATH: process.env.PATH, HOME: home, CLAUDE_PLUGIN_ROOT: pluginRoot, ...extraEnv },
      encoding: "utf8",
    });
    return { status: r.status, out: r.stdout, err: r.stderr };
  } finally {
    rmSync(home, { recursive: true, force: true });
  }
}

describe("SessionStart hook", () => {
  test("fires on startup, resume, clear, and compact, and is named for the user", () => {
    expect(sessionStart.matcher).toBe("startup|resume|clear|compact");
    expect(sessionStart.hooks[0].statusMessage).toBe(SESSION_START_STATUS);
  });

  test("the mandate names only skills that exist", () => {
    const named = [...mandate.matchAll(/(?:dstack:|`\/)([a-z0-9-]+)/g)].map((m) => m[1]);
    const skills = new Set(agentSkills(join(pluginRoot, "skills")).map(({ name }) => name));
    expect(named).toContain("de-mode");
    expect(named.filter((name) => !skills.has(name))).toEqual([]);
  });

  for (const arg of ["cursor", "codex", ""]) {
    test(`fails on runtime argument ${JSON.stringify(arg)}`, () => {
      const r = runHook(null, {}, `"\${CLAUDE_PLUGIN_ROOT}/hooks/session-start.sh" ${arg}`);
      expect(r.status).not.toBe(0);
      expect(r.out).toBe("");
      expect(r.err.trimEnd().split("\n")).toEqual([`session-start.sh: unknown runtime '${arg}' (expected claude)`]);
    });
  }

  test("injects the mandate when no sheet exists", () => {
    expect(runHook(null)).toEqual({ status: 0, out: injected, err: "" });
  });

  for (const { name, sheet, off } of sheetCases) {
    test(`${off ? "injects nothing" : "injects the mandate"} when the sheet has ${name}`, () => {
      expect(runHook(sheet)).toEqual({ status: 0, out: off ? "" : injected, err: "" });
    });
  }

  // A cloud session starts with an empty home, so no user sheet survives it.
  for (const [label, value, off] of sessionHookValues) {
    test(`${off ? "injects nothing" : "injects the mandate"} when DSTACK_SESSION_HOOK is ${label} and no sheet exists`, () => {
      expect(runHook(null, { DSTACK_SESSION_HOOK: value })).toEqual({ status: 0, out: off ? "" : injected, err: "" });
    });
  }

  for (const [value, sheet] of [["off", "session hook: on\n"], ["on", "session hook: off\n"]]) {
    test(`injects nothing when DSTACK_SESSION_HOOK is "${value}" and the sheet has "${sheet.trim()}"`, () => {
      expect(runHook(sheet, { DSTACK_SESSION_HOOK: value })).toEqual({ status: 0, out: "", err: "" });
    });
  }

  test("a project's own sheet replaces the user's sheet", () => {
    const home = mkdtempSync(join(tmpdir(), "dstack-hook-"));
    const project = join(home, "project");
    const sheet = (dir, text) => {
      mkdirSync(dir, { recursive: true });
      writeFileSync(join(dir, "dstack-models.md"), text);
    };
    const run = (projectDir) =>
      spawnSync("sh", ["-c", command], {
        env: { PATH: process.env.PATH, HOME: home, CLAUDE_PLUGIN_ROOT: pluginRoot, CLAUDE_PROJECT_DIR: projectDir },
        encoding: "utf8",
      }).stdout;
    try {
      mkdirSync(project);
      sheet(join(home, ".claude"), "session hook: off\n");
      expect(run(project)).toBe("");
      sheet(join(project, ".claude"), "session hook: on\n");
      expect(run(project)).toBe(injected);
      expect(run(undefined)).toBe("");
      sheet(join(project, ".claude"), "session hook: off\n");
      rmSync(join(home, ".claude"), { recursive: true });
      expect(run(project)).toBe("");
    } finally {
      rmSync(home, { recursive: true, force: true });
    }
  });

  // Claude Code sets CLAUDE_PROJECT_DIR to the directory it starts in, which
  // can be below the repository root that holds the committed sheet.
  test("a session started in a subdirectory reads the repository's sheet", () => {
    const home = mkdtempSync(join(tmpdir(), "dstack-hook-"));
    const repo = join(home, "repo");
    try {
      mkdirSync(join(repo, ".claude"), { recursive: true });
      mkdirSync(join(repo, "sub", "deep"), { recursive: true });
      writeFileSync(join(repo, ".claude", "dstack-models.md"), "session hook: off\n");
      expect(spawnSync("git", ["init", repo]).status).toBe(0);
      const out = spawnSync("sh", ["-c", command], {
        env: { PATH: process.env.PATH, HOME: home, CLAUDE_PLUGIN_ROOT: pluginRoot, CLAUDE_PROJECT_DIR: join(repo, "sub", "deep") },
        encoding: "utf8",
      }).stdout;
      expect(out).toBe("");
    } finally {
      rmSync(home, { recursive: true, force: true });
    }
  });

  test("CLAUDE_CONFIG_DIR moves the user's sheet", () => {
    const home = mkdtempSync(join(tmpdir(), "dstack-hook-"));
    const config = join(home, "elsewhere");
    try {
      mkdirSync(config);
      writeFileSync(join(config, "dstack-models.md"), "session hook: off\n");
      const out = spawnSync("sh", ["-c", command], {
        env: { PATH: process.env.PATH, HOME: home, CLAUDE_PLUGIN_ROOT: pluginRoot, CLAUDE_CONFIG_DIR: config },
        encoding: "utf8",
      }).stdout;
      expect(out).toBe("");
    } finally {
      rmSync(home, { recursive: true, force: true });
    }
  });
});
