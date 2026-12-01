// hooks/hooks.json runs one command in two shells: sh (Git Bash on Windows)
// runs session-start.sh, and PowerShell, which Claude Code falls back to on a
// Windows machine without Git Bash, runs session-start.ps1. validateHooks
// checks that every script the command names exists, and that a script the
// command runs as a program carries its executable bit.
import { describe, expect, test } from "bun:test";
import { readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

import { validateHooks } from "../tools/generate.mjs";

const pluginRoot = fileURLToPath(new URL("../plugins/dstack/", import.meta.url));
const hooksJson = readFileSync(join(pluginRoot, "hooks/hooks.json"), "utf8");
const command = JSON.parse(hooksJson).hooks.SessionStart[0].hooks[0].command;

const hooksFile = (cmd) =>
  JSON.stringify({ hooks: { SessionStart: [{ matcher: "startup", hooks: [{ type: "command", command: cmd }] }] } });
const stats = (modes) => (rel) => (Object.hasOwn(modes, rel) ? { mode: modes[rel] } : undefined);

describe("hooks.json", () => {
  test("the committed file passes validation against the plugin tree", () => {
    const statOf = (rel) => {
      try {
        return statSync(join(pluginRoot, rel));
      } catch {
        return undefined;
      }
    };
    // Windows checkouts carry no executable bit, so only the shape and the
    // paths are checked there; CI's Linux job checks the bit.
    expect(() => validateHooks(hooksJson, { statOf, checkExecutable: process.platform !== "win32" })).not.toThrow();
  });

  test("the command names both scripts, the shell one as a program and the PowerShell one as an argument", () => {
    const lines = command.split("\n");
    expect(lines.some((line) => line.startsWith('"${CLAUDE_PLUGIN_ROOT}/hooks/session-start.sh" claude'))).toBe(true);
    expect(lines.some((line) => line.includes('-File "${CLAUDE_PLUGIN_ROOT}/hooks/session-start.ps1" claude'))).toBe(true);
  });
});

describe("validateHooks executable rule", () => {
  const polyglot = 'echo `# <#` >/dev/null\n"${CLAUDE_PLUGIN_ROOT}/a.sh" claude; exit\n#> > $null\npowershell -File "${CLAUDE_PLUGIN_ROOT}/b.ps1" claude';

  test("a script that opens a later line must be executable", () => {
    expect(() => validateHooks(hooksFile(polyglot), { statOf: stats({ "a.sh": 0o644, "b.ps1": 0o644 }) })).toThrow(
      "SessionStart: a.sh is not executable",
    );
  });

  test("a script passed as an argument need not be executable", () => {
    expect(() => validateHooks(hooksFile(polyglot), { statOf: stats({ "a.sh": 0o755, "b.ps1": 0o644 }) })).not.toThrow();
  });

  test("a script the command names must exist", () => {
    expect(() => validateHooks(hooksFile(polyglot), { statOf: stats({ "a.sh": 0o755 }) })).toThrow(
      "SessionStart: b.ps1 does not exist in the plugin",
    );
  });

  test("a single-line command that opens with a script still needs the bit", () => {
    expect(() => validateHooks(hooksFile('"${CLAUDE_PLUGIN_ROOT}/a.sh" claude'), { statOf: stats({ "a.sh": 0o644 }) })).toThrow(
      "SessionStart: a.sh is not executable",
    );
  });
});
