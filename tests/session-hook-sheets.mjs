// The off-switch grammar both SessionStart implementations must agree on:
// session-start.sh and session-start.ps1. The sheet is
// UTF-8, or UTF-16 LE when it starts with that byte-order mark, which is what
// Windows PowerShell 5.1's `>` writes. A leading byte-order mark is dropped,
// lines end at LF, and one CR before the LF is dropped; any other CR is part of
// the line, and so is a NUL. Only a line that is then exactly
// `session hook: off` disables injection. A sheet that cannot be read as a
// file, or that starts with the UTF-16 LE byte-order mark but is not valid
// UTF-16 LE, leaves injection on, as a missing sheet does.
import { chmodSync, mkdirSync, writeFileSync } from "node:fs";

export const UNREADABLE = Symbol("unreadable sheet");
export const NO_READ_PERMISSION = Symbol("sheet without read permission");

// chmod cannot deny a read on Windows, or to root.
export const chmodDeniesReads = process.platform !== "win32" && process.getuid?.() !== 0;

export const sheetCases = [
  { name: "no session hook line", sheet: "bug-fix: configured-model\n", off: false },
  { name: "on", sheet: "bug-fix: configured-model\nsession hook: on\n", off: false },
  { name: "off", sheet: "bug-fix: configured-model\nsession hook: off\n", off: true },
  { name: "off without a trailing newline", sheet: "session hook: off", off: true },
  { name: "off with CRLF endings", sheet: "bug-fix: configured-model\r\nsession hook: off\r\n", off: true },
  { name: "off after a byte-order mark", sheet: "﻿session hook: off\n", off: true },
  { name: "off in UTF-16 LE after a byte-order mark", sheet: Buffer.from("﻿session hook: off\r\n", "utf16le"), off: true },
  { name: "off in UTF-16 LE with an odd byte count", sheet: Buffer.concat([Buffer.from("\ufeffsession hook: off\n", "utf16le"), Buffer.from([0x0a])]), off: false },
  { name: "off in UTF-16 LE after an unpaired surrogate", sheet: Buffer.from("\ufeff\ud800\nsession hook: off\n", "utf16le"), off: false },
  { name: "off in UTF-16 LE after two byte-order marks", sheet: Buffer.from("\ufeff\ufeffsession hook: off\n", "utf16le"), off: false },
  { name: "off in UTF-16 LE without a byte-order mark", sheet: Buffer.from("session hook: off\n", "utf16le"), off: false },
  { name: "a NUL inside off", sheet: "session hook: o\u0000ff\n", off: false },
  { name: "off after a line holding a NUL", sheet: "bug-fix: m\u0000\nsession hook: off\n", off: true },
  { name: "off after a byte that is not UTF-8", sheet: Buffer.concat([Buffer.from("note: caf"), Buffer.from([0xe9]), Buffer.from("\nsession hook: off\n")]), off: true },
  { name: "a CR before the LF and another after off", sheet: "session hook: off\r\r\n", off: false },
  { name: "lone CRs around off", sheet: "a\rsession hook: off\r", off: false },
  { name: "a CR inside off", sheet: "session hook: o\rff\n", off: false },
  { name: "capitalised key", sheet: "Session hook: off\n", off: false },
  { name: "uppercase value", sheet: "session hook: OFF\n", off: false },
  { name: "leading space", sheet: " session hook: off\n", off: false },
  { name: "trailing space", sheet: "session hook: off \n", off: false },
  { name: "longer value", sheet: "session hook: offline\n", off: false },
  { name: "two byte-order marks before off", sheet: "\ufeff\ufeffsession hook: off\n", off: false },
  { name: "a zero-width space before off", sheet: "\u200bsession hook: off\n", off: false },
  { name: "a directory in place of the file", sheet: UNREADABLE, off: false },
  ...(chmodDeniesReads ? [{ name: "no read permission on the file", sheet: NO_READ_PERMISSION, off: false }] : []),
];

// DSTACK_SESSION_HOOK values as [label, value, turns the hook off]. Only the
// exact bytes `off` count, so a zero-width or soft-hyphen variant injects in
// PowerShell as it does in sh.
export const sessionHookValues = [
  ['"off"', "off", true],
  ['"on"', "on", false],
  ['"OFF"', "OFF", false],
  ["empty", "", false],
  ['"off" with a trailing zero-width space', "off" + String.fromCharCode(0x200b), false],
  ['"off" after a soft hyphen', String.fromCharCode(0xad) + "off", false],
];

// Write a case's sheet at path; UNREADABLE puts a directory there instead, and
// NO_READ_PERMISSION an off sheet that only a reader ignoring permissions could see.
export function writeSheet(path, sheet) {
  if (sheet === UNREADABLE) mkdirSync(path);
  else if (sheet === NO_READ_PERMISSION) {
    writeFileSync(path, "session hook: off\n");
    chmodSync(path, 0o000);
  } else writeFileSync(path, sheet);
}

// The approval-mode grammar both SessionStart implementations must agree on.
// [label, sheet, environment, mode the hook must inject]
export const modeCases = [
  ["no sheet, no variable: the default", null, {}, "judgment-only"],
  ["a sheet without an approval line", "bug-fix: configured-model\n", {}, "judgment-only"],
  ["sheet judgment-only", "approval mode: judgment-only\n", {}, "judgment-only"],
  ["sheet confirm-each", "approval mode: confirm-each\n", {}, "confirm-each"],
  ["sheet confirm-each, no trailing newline", "approval mode: confirm-each", {}, "confirm-each"],
  ["sheet confirm-each with CRLF", "bug-fix: m\r\napproval mode: confirm-each\r\n", {}, "confirm-each"],
  ["sheet judgment-only with CRLF", "approval mode: judgment-only\r\n", {}, "judgment-only"],
  ["a misspelled value counts as confirm-each", "approval mode: judgement-only\n", {}, "confirm-each"],
  ["a capitalised value counts as confirm-each", "approval mode: Judgment-Only\n", {}, "confirm-each"],
  ["a trailing space counts as confirm-each", "approval mode: judgment-only \n", {}, "confirm-each"],
  ["an empty value counts as confirm-each", "approval mode:\n", {}, "confirm-each"],
  // The key is found whatever its letter case or spelling, so a typo in the key never asks for less.
  ["a capitalised key naming confirm-each", "Approval mode: confirm-each\n", {}, "confirm-each"],
  ["an upper-case key naming confirm-each", "APPROVAL MODE: confirm-each\n", {}, "confirm-each"],
  ["a capitalised key naming judgment-only still works", "Approval Mode: judgment-only\n", {}, "judgment-only"],
  ["a hyphenated key naming confirm-each", "approval-mode: confirm-each\n", {}, "confirm-each"],
  ["an underscored key counts as confirm-each", "approval_mode: judgment-only\n", {}, "confirm-each"],
  ["a space before the colon, confirm-each", "approval mode : confirm-each\n", {}, "confirm-each"],
  ["a space before the colon, judgment-only", "approval mode : judgment-only\n", {}, "judgment-only"],
  ["an indented line counts as confirm-each", " approval mode: confirm-each\n", {}, "confirm-each"],
  ["an indented judgment-only line counts as confirm-each", "\tapproval mode: judgment-only\n", {}, "confirm-each"],
  ["a missing colon counts as confirm-each", "approval mode judgment-only\n", {}, "confirm-each"],
  ["a key line later in the sheet", "bug-fix: m\nfeature: m\nAPPROVAL MODE: confirm-each\n", {}, "confirm-each"],
  ["an unrelated line that merely mentions approvals", "approvals: manual\n", {}, "judgment-only"],
  ["two spaces after the colon count as confirm-each", "approval mode:  judgment-only\n", {}, "confirm-each"],
  ["the first line wins: confirm-each first", "approval mode: confirm-each\napproval mode: judgment-only\n", {}, "confirm-each"],
  ["the first line wins: judgment-only first", "approval mode: judgment-only\napproval mode: confirm-each\n", {}, "judgment-only"],
  ["the variable alone", null, { DSTACK_APPROVAL_MODE: "confirm-each" }, "confirm-each"],
  ["the variable beats a sheet that asks for more", "approval mode: confirm-each\n", { DSTACK_APPROVAL_MODE: "judgment-only" }, "judgment-only"],
  ["the variable beats a sheet that asks for less", "approval mode: judgment-only\n", { DSTACK_APPROVAL_MODE: "confirm-each" }, "confirm-each"],
  ["an empty variable is ignored", "approval mode: confirm-each\n", { DSTACK_APPROVAL_MODE: "" }, "confirm-each"],
  ["a garbage variable counts as confirm-each", null, { DSTACK_APPROVAL_MODE: "none" }, "confirm-each"],
  ["a garbage variable beats a judgment-only sheet", "approval mode: judgment-only\n", { DSTACK_APPROVAL_MODE: "yolo" }, "confirm-each"],
];
