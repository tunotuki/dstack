// The Windows side of the SessionStart hook. Claude Code runs the hooks.json
// command through Git Bash on Windows, which runs hooks/session-start.sh, and
// through PowerShell when Git Bash is missing, which runs
// hooks/session-start.ps1. Both scripts must agree on the off-switch grammar,
// so each runs the same sheet cases here, on a Windows host.
import { describe, expect, test } from "bun:test";
import { spawnSync } from "node:child_process";
import { cpSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

import { modeCases, sessionHookValues, sheetCases, writeSheet } from "./session-hook-sheets.mjs";

const pluginRoot = fileURLToPath(new URL("../plugins/dstack/", import.meta.url));
const mandate = readFileSync(join(pluginRoot, "hooks/session-start-context.md"), "utf8");
// The hook adds the approval mode after the mandate; judgment-only is the default.
const injected = `${mandate}\n${readFileSync(join(pluginRoot, "hooks/approval-judgment-only.md"), "utf8")}`;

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
    expect({ ...r, out: r.out.replaceAll("\r\n", "\n") }).toEqual({ status: 0, out: injected.replaceAll("\r\n", "\n"), err: "" });
  });

  for (const [label, value, off] of sessionHookValues) {
    test(`${off ? "injects nothing" : "injects the context"} when DSTACK_SESSION_HOOK is ${label} and no sheet exists`, () => {
      const r = runPowerShell({ env: { DSTACK_SESSION_HOOK: value } });
      expect({ ...r, out: r.out.replaceAll("\r\n", "\n") }).toEqual({ status: 0, out: off ? "" : injected.replaceAll("\r\n", "\n"), err: "" });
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
      expect({ ...r, out: r.out.replaceAll("\r\n", "\n") }).toEqual({ status: 0, out: off ? "" : injected.replaceAll("\r\n", "\n"), err: "" });
    });
  }

  // The approval mode: the same cases session-hook.sh passes in approval-modes.test.mjs.
  const modeTexts = Object.fromEntries(["judgment-only", "confirm-each"].map((m) => [m, readFileSync(join(pluginRoot, `hooks/approval-${m}.md`), "utf8")]));
  for (const [label, sheet, env, mode] of modeCases) {
    test(`approval mode: ${label} -> ${mode}`, () => {
      const r = runPowerShell({ sheet: sheet ?? undefined, env });
      expect({ ...r, out: r.out.replaceAll("\r\n", "\n") }).toEqual({ status: 0, out: `${mandate}\n${modeTexts[mode]}`.replaceAll("\r\n", "\n"), err: "" });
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

// Without Git Bash, Claude Code hands the same command to PowerShell and
// rewrites ${CLAUDE_PLUGIN_ROOT} to ${env:CLAUDE_PLUGIN_ROOT} first (observed
// with Claude Code 2.1.268 on Windows, where a parse error echoed the rewritten
// line). The command's block comment hides the shell lines from PowerShell.
describe.skipIf(skip)("Windows PowerShell runs the hooks.json command", () => {
  const command = JSON.parse(readFileSync(join(pluginRoot, "hooks/hooks.json"), "utf8")).hooks.SessionStart[0].hooks[0].command;
  const run = ({ sheet, env: extra = {} } = {}) => {
    const fixture = mkdtempSync(join(tmpdir(), "dstack windows command "));
    try {
      const plugin = join(fixture, "plugin with spaces");
      const profile = join(fixture, "user profile");
      cpSync(join(pluginRoot, "hooks"), join(plugin, "hooks"), { recursive: true });
      mkdirSync(profile);
      if (sheet !== undefined) {
        mkdirSync(join(profile, ".claude"), { recursive: true });
        writeSheet(join(profile, ".claude", "dstack-models.md"), sheet);
      }
      const result = spawnSync(
        "powershell.exe",
        ["-NoProfile", "-Command", command.replaceAll("${CLAUDE_PLUGIN_ROOT}", "${env:CLAUDE_PLUGIN_ROOT}")],
        { env: { ...windowsEnv(fixture, profile), CLAUDE_PLUGIN_ROOT: plugin, ...extra }, encoding: "utf8" },
      );
      if (result.error) throw result.error;
      return { status: result.status, out: result.stdout.replaceAll("\r\n", "\n"), err: result.stderr };
    } finally {
      rmSync(fixture, { recursive: true, force: true });
    }
  };

  test("injects the mandate and nothing else", () => {
    expect(run()).toEqual({ status: 0, out: injected.replaceAll("\r\n", "\n"), err: "" });
  });

  test("honors the sheet and environment opt-outs", () => {
    expect(run({ sheet: "session hook: off\r\n" })).toEqual({ status: 0, out: "", err: "" });
    expect(run({ env: { DSTACK_SESSION_HOOK: "off" } })).toEqual({ status: 0, out: "", err: "" });
  });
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
    expect(run()).toEqual({ status: 0, out: injected.replaceAll("\r\n", "\n"), err: "" });
  });

  test.skipIf(!gitBash)("honors the sheet and environment opt-outs", () => {
    expect(run({ sheet: "session hook: off\r\n" })).toEqual({ status: 0, out: "", err: "" });
    expect(run({ env: { DSTACK_SESSION_HOOK: "off" } })).toEqual({ status: 0, out: "", err: "" });
  });
});
