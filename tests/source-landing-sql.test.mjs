// source-landing ships landing-checks.sql in references/. These tests run it,
// unedited apart from its placeholders, on SQLite with synthetic deliveries
// that reach every branch.
import { Database } from "bun:sqlite";
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const skills = fileURLToPath(new URL("../plugins/dstack/skills", import.meta.url));
const template = readFileSync(join(skills, "source-landing/references/landing-checks.sql"), "utf8");

const q = (v) => (v === null ? "null" : typeof v === "number" ? String(v) : `'${v}'`);

// receipt: [delivery_id, seq, window_start, window_end, expected_rows, content_hash]
const receiptsSql = (rows) =>
  rows.length
    ? rows
        .map(
          ([id, seq, ws, we, n, h]) =>
            `select ${q(id)} as delivery_id, ${q(seq)} as seq, ${q(ws)} as window_start, ${q(we)} as window_end, ${q(n)} as expected_rows, ${q(h)} as content_hash`,
        )
        .join(" union all ")
    : "select null as delivery_id, null as seq, null as window_start, null as window_end, null as expected_rows, null as content_hash where 0";

// landed: { delivery_id: row count }
const rawSql = (landed) => {
  const parts = Object.entries(landed).flatMap(([id, n]) => Array.from({ length: n }, () => `select ${q(id)} as delivery_id`));
  return parts.length ? parts.join(" union all ") : "select null as delivery_id where 0";
};

function check(receipts, landed) {
  for (const placeholder of ["{{receipts}}", "{{raw}}"]) expect(template.split(placeholder).length).toBe(2);
  const sql = template.replace("{{receipts}}", receiptsSql(receipts)).replace("{{raw}}", rawSql(landed));
  expect(sql).not.toMatch(/\{\{\w+\}\}/);
  return new Database(":memory:").query(sql).all();
}

const d1 = ["d1", 1, "2026-03-01", "2026-03-02", 3, "h1"];
const d2 = ["d2", 2, "2026-03-02", "2026-03-03", 2, "h2"];
const d3 = ["d3", 3, "2026-03-03", "2026-03-04", 4, "h3"];

const row = (delivery_id, receipt, expected_rows, landed_rows, flags = {}) => {
  const { seq_gap = 0, window_gap = 0, resent = 0 } = flags;
  const count_ok = receipt === 1 && expected_rows === landed_rows ? 1 : 0;
  return {
    delivery_id,
    receipt,
    expected_rows,
    landed_rows,
    count_ok,
    seq_gap,
    window_gap,
    resent,
    ok: count_ok && !seq_gap && !window_gap ? 1 : 0,
  };
};

describe("source-landing landing-checks.sql", () => {
  test("passes when every delivery landed the rows it reported, in sequence", () => {
    expect(check([d1, d2, d3], { d1: 3, d2: 2, d3: 4 })).toEqual([row("d1", 1, 3, 3), row("d2", 1, 2, 2), row("d3", 1, 4, 4)]);
  });

  test("fails a delivery that landed fewer rows than the source reported", () => {
    expect(check([d1, d2], { d1: 3, d2: 1 })[1]).toEqual(row("d2", 1, 2, 1));
  });

  test("fails a delivery that has a receipt and no rows", () => {
    expect(check([d1, d2], { d1: 3 })[1]).toEqual(row("d2", 1, 2, 0));
  });

  test("passes an empty delivery that the source reported as empty", () => {
    expect(check([["d1", 1, "2026-03-01", "2026-03-02", 0, "h1"]], {})).toEqual([row("d1", 1, 0, 0)]);
  });

  test("flags a jump in the sequence even when the windows join up", () => {
    const skipped = ["d3", 4, "2026-03-03", "2026-03-04", 4, "h3"];
    expect(check([d1, d2, skipped], { d1: 3, d2: 2, d3: 4 })[2]).toEqual(row("d3", 1, 4, 4, { seq_gap: 1 }));
  });

  test("a delivery that never arrived shows as a jump in the sequence and a gap in the windows", () => {
    const afterLost = ["d4", 4, "2026-03-04", "2026-03-05", 4, "h4"];
    expect(check([d1, d2, afterLost], { d1: 3, d2: 2, d4: 4 })[2]).toEqual(row("d4", 1, 4, 4, { seq_gap: 1, window_gap: 1 }));
  });

  test("flags a window that starts after the previous one ended", () => {
    const later = ["d3", 3, "2026-03-05", "2026-03-06", 4, "h3"];
    expect(check([d1, d2, later], { d1: 3, d2: 2, d3: 4 })[2]).toEqual(row("d3", 1, 4, 4, { window_gap: 1 }));
  });

  test("does not flag an overlapping window, a lookback on purpose", () => {
    const overlap = ["d2", 2, "2026-03-01", "2026-03-03", 2, "h2"];
    expect(check([d1, overlap], { d1: 3, d2: 2 }).map((r) => r.window_gap)).toEqual([0, 0]);
  });

  test("does not flag short windows that follow a long one and sit inside it", () => {
    const long = ["d1", 1, "2026-03-01", "2026-03-10", 3, "h1"];
    const a = ["d2", 2, "2026-03-02", "2026-03-03", 2, "h2"];
    const b = ["d3", 3, "2026-03-04", "2026-03-05", 4, "h3"];
    expect(check([long, a, b], { d1: 3, d2: 2, d3: 4 }).map((r) => r.window_gap)).toEqual([0, 0, 0]);
  });

  test("still flags a gap after the latest end of all earlier windows", () => {
    const long = ["d1", 1, "2026-03-01", "2026-03-10", 3, "h1"];
    const a = ["d2", 2, "2026-03-02", "2026-03-03", 2, "h2"];
    const b = ["d3", 3, "2026-03-12", "2026-03-13", 4, "h3"];
    expect(check([long, a, b], { d1: 3, d2: 2, d3: 4 }).map((r) => r.window_gap)).toEqual([0, 0, 1]);
  });

  test("does not report deliveries without a content_hash as re-sent", () => {
    const noHash = [["d1", null, "2026-03-01", "2026-03-02", 3, null], ["d2", null, "2026-03-02", "2026-03-03", 2, null]];
    expect(check(noHash, { d1: 3, d2: 2 }).map((r) => r.resent)).toEqual([0, 0]);
  });

  test("reports a re-sent delivery, and does not fail it", () => {
    const resent = ["d2", 2, "2026-03-02", "2026-03-03", 3, "h1"];
    expect(check([d1, resent], { d1: 3, d2: 3 })[1]).toEqual(row("d2", 1, 3, 3, { resent: 1 }));
  });

  test("fails raw rows that no receipt accounts for", () => {
    expect(check([d1], { d1: 3, d9: 5 })).toEqual([row("d1", 1, 3, 3), row("d9", 0, null, 5)]);
  });

  test("a stream with no sequence is checked on windows and counts only", () => {
    const noSeq = [["d1", null, "2026-03-01", "2026-03-02", 3, "h1"], ["d2", null, "2026-03-02", "2026-03-03", 2, "h2"]];
    expect(check(noSeq, { d1: 3, d2: 2 }).map((r) => r.ok)).toEqual([1, 1]);
  });

  test("returns no rows when both sides are empty", () => {
    expect(check([], {})).toEqual([]);
  });
});
