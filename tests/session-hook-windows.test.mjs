// The Windows side of the SessionStart hook. Claude Code runs
// hooks/session-start.sh through Git Bash on Windows, and
// hooks/session-start.ps1 is its native PowerShell twin. Both must agree on the
// off-switch grammar, so each runs the same sheet cases here, on a Windows host.
import { describe, expect, test } from "bun:test";
import { spawnSync } from "node:child_process";
import { cpSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

import { sessionHookValues, sheetCases, writeSheet } from "./session-hook-sheets.mjs";

const pluginRoot = fileURLToPath(new URL("../plugins/dstack/", import.meta.url));
const mandate = readFileSync(join(pluginRoot, "hooks/session-start-context.md"), "utf8");

// CI's Windows job sets this, so a platform check that misfires fails there
// instead of skipping every test.
const required = process.env.DSTACK_REQUIRE_WINDOWS_HOOK === "1";
const skip = process.platform !== "win32" && !required;

function windowsEnv(fixture, profile) {
  const env = {
    SystemRoot: process.env.SystemRoot,
    PATH: join(process.env.SystemRoot, "System32/WindowsPowerShell/v1.0"),
    PATHEXT: process.env.PATHEXT,
    USERPROFILE: profile,
    HOME: join(fixture, "other home"),
    PSExecutionPolicyPreference: "Restricted",
  };
  for (const name of ["TEMP", "TMP", "LOCALAPPDATA", "APPDATA", "ProgramData", "PSModulePath"]) {
    if (process.env[name] !== undefined) env[name] = process.env[name];
  }
  return env;
}

function runPowerShell({ sheet, context = mandate, env: extra = {} } = {}) {
  const fixture = mkdtempSync(join(tmpdir(), "dstack windows hook "));
  try {
    const plugin = join(fixture, "plugin with spaces");
    const profile = join(fixture, "user profile");
    cpSync(join(pluginRoot, "hooks"), join(plugin, "hooks"), { recursive: true });
    if (sheet !== undefined) {
      mkdirSync(join(profile, ".claude"), { recursive: true });
      writeSheet(join(profile, ".claude", "dstack-models.md"), sheet);
    }
    const contextPath = join(plugin, "hooks/session-start-context.md");
    if (context === null) rmSync(contextPath);
    else writeFileSync(contextPath, context);
    const result = spawnSync(
      "powershell.exe",
      ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", join(plugin, "hooks/session-start.ps1"), "claude"],
      { env: { ...windowsEnv(fixture, profile), ...extra }, encoding: "utf8" },
    );
    if (result.error) throw result.error;
    return { status: result.status, out: result.stdout, err: result.stderr };
  } finally {
    rmSync(fixture, { recursive: true, force: true });
  }
}

describe.skipIf(skip)("Windows PowerShell SessionStart hook", () => {
  test("injects the mandate without a sheet or Bash", () => {
    const r = runPowerShell();
    expect({ ...r, out: r.out.replaceAll("\r\n", "\n") }).toEqual({ status: 0, out: mandate.replaceAll("\r\n", "\n"), err: "" });
  });

  for (const [label, value, off] of sessionHookValues) {
    test(`${off ? "injects nothing" : "injects the context"} when DSTACK_SESSION_HOOK is ${label} and no sheet exists`, () => {
      const r = runPowerShell({ env: { DSTACK_SESSION_HOOK: value } });
      expect({ ...r, out: r.out.replaceAll("\r\n", "\n") }).toEqual({ status: 0, out: off ? "" : mandate.replaceAll("\r\n", "\n"), err: "" });
    });
  }

  for (const [value, sheet] of [["off", "session hook: on\n"], ["on", "session hook: off\n"]]) {
    test(`injects nothing when DSTACK_SESSION_HOOK is "${value}" and the sheet has "${sheet.trim()}"`, () => {
      expect(runPowerShell({ sheet, env: { DSTACK_SESSION_HOOK: value } })).toEqual({ status: 0, out: "", err: "" });
    });
  }

  for (const { name, sheet, off } of sheetCases) {
    test(`${off ? "injects nothing" : "injects the context"} when the sheet has ${name}`, () => {
      const r = runPowerShell({ sheet });
      expect({ ...r, out: r.out.replaceAll("\r\n", "\n") }).toEqual({ status: 0, out: off ? "" : mandate.replaceAll("\r\n", "\n"), err: "" });
    });
  }

  test("CLAUDE_CONFIG_DIR takes precedence over USERPROFILE", () => {
    const fixture = mkdtempSync(join(tmpdir(), "dstack windows config "));
    try {
      const config = join(fixture, "config home");
      mkdirSync(config);
      writeFileSync(join(config, "dstack-models.md"), "session hook: off\r\n");
      expect(runPowerShell({ env: { CLAUDE_CONFIG_DIR: config } })).toEqual({ status: 0, out: "", err: "" });
    } finally {
      rmSync(fixture, { recursive: true, force: true });
    }
  });

  test("fails when the context cannot be read", () => {
    const r = runPowerShell({ context: null });
    expect(r.status).not.toBe(0);
    expect(r.out).toBe("");
  });

  for (const arg of ["codex", ""]) {
    test(`fails on runtime argument ${JSON.stringify(arg)}`, () => {
      const result = spawnSync(
        "powershell.exe",
        ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", join(pluginRoot, "hooks/session-start.ps1"), ...(arg ? [arg] : [])],
        { encoding: "utf8" },
      );
      expect(result.status).toBe(2);
      expect(result.stderr).toContain(`session-start.ps1: unknown runtime '${arg}' (expected claude)`);
    });
  }
});

// The Git Bash that Claude Code uses on Windows. Git for Windows ships it in
// Program Files; a machine without it skips, and CI requires it.
const gitBash = [process.env.ProgramFiles, process.env["ProgramFiles(x86)"], process.env.LOCALAPPDATA && join(process.env.LOCALAPPDATA, "Programs")]
  .filter(Boolean)
  .map((dir) => join(dir, "Git", "bin", "bash.exe"))
  .find((path) => existsSync(path));

describe.skipIf(skip)("Windows Git Bash SessionStart hook", () => {
  const run = ({ sheet, env: extra = {} } = {}) => {
    const fixture = mkdtempSync(join(tmpdir(), "dstack windows bash "));
    try {
      const profile = join(fixture, "user profile");
      mkdirSync(profile);
      if (sheet !== undefined) {
        mkdirSync(join(profile, ".claude"), { recursive: true });
        writeSheet(join(profile, ".claude", "dstack-models.md"), sheet);
      }
      const hooks = JSON.parse(readFileSync(join(pluginRoot, "hooks/hooks.json"), "utf8")).hooks.SessionStart[0].hooks[0].command;
      const plugin = pluginRoot.replaceAll("\\", "/").replace(/\/$/, "");
      const result = spawnSync(gitBash, ["-c", hooks.replaceAll("${CLAUDE_PLUGIN_ROOT}", plugin)], {
        env: { ...windowsEnv(fixture, profile), HOME: profile, CLAUDE_PLUGIN_ROOT: plugin, ...extra },
        encoding: "utf8",
      });
      if (result.error) throw result.error;
      return { status: result.status, out: result.stdout.replaceAll("\r\n", "\n"), err: result.stderr };
    } finally {
      rmSync(fixture, { recursive: true, force: true });
    }
  };

  test("Git for Windows is installed", () => {
    if (required) expect(gitBash).toBeDefined();
    else if (!gitBash) console.warn("Git for Windows not found; skipping its Bash hook tests");
  });

  test.skipIf(!gitBash)("injects the mandate without a sheet", () => {
    expect(run()).toEqual({ status: 0, out: mandate.replaceAll("\r\n", "\n"), err: "" });
  });

  test.skipIf(!gitBash)("honors the sheet and environment opt-outs", () => {
    expect(run({ sheet: "session hook: off\r\n" })).toEqual({ status: 0, out: "", err: "" });
    expect(run({ env: { DSTACK_SESSION_HOOK: "off" } })).toEqual({ status: 0, out: "", err: "" });
  });
});
