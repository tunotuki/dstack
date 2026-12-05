// ingest-patterns ships compare-periods.sql in references/. These tests run it,
// unedited apart from its placeholders, on SQLite with synthetic rows that
// reach every branch. The same SQL runs on DuckDB against real dbt builds in
// tests/dbt/ingest_scenarios.py.
import { Database } from "bun:sqlite";
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const skills = fileURLToPath(new URL("../plugins/dstack/skills", import.meta.url));
const template = readFileSync(join(skills, "ingest-patterns/references/compare-periods.sql"), "utf8");

const keyed = (pairs) =>
  pairs.length
    ? pairs.map(([key, period]) => `select '${key}' as row_key, '${period}' as period`).join(" union all ")
    : "select null as row_key, null as period where 0";

function compare(source, target) {
  for (const placeholder of ["{{source}}", "{{target}}"]) expect(template.split(placeholder).length).toBe(2);
  const sql = template.replace("{{source}}", keyed(source)).replace("{{target}}", keyed(target));
  expect(sql).not.toMatch(/\{\{\w+\}\}/);
  return new Database(":memory:").query(sql).all();
}

const row = (period, source_keys, target_rows, missing_rows, extra_rows, repeated_rows) => ({
  period,
  source_keys,
  target_rows,
  missing_rows,
  extra_rows,
  repeated_rows,
  ok: missing_rows === 0 && extra_rows === 0 && repeated_rows === 0 ? 1 : 0,
});

describe("ingest-patterns compare-periods.sql", () => {
  test("passes when every period holds the same keys once", () => {
    const keys = [["e1", "d1"], ["e2", "d1"], ["e3", "d2"]];
    expect(compare(keys, keys)).toEqual([row("d1", 2, 2, 0, 0, 0), row("d2", 1, 1, 0, 0, 0)]);
  });

  test("names the period of a missed row", () => {
    expect(compare([["e1", "d1"], ["e2", "d2"], ["e5", "d2"]], [["e1", "d1"], ["e2", "d2"]])).toEqual([
      row("d1", 1, 1, 0, 0, 0),
      row("d2", 2, 1, 1, 0, 0),
    ]);
  });

  test("counts a re-sent source row once, and a doubled target row as repeated", () => {
    expect(compare([["e1", "d1"], ["e1", "d1"]], [["e1", "d1"], ["e1", "d1"]])).toEqual([row("d1", 1, 2, 0, 0, 1)]);
  });

  test("counts a target row the source lacks as extra, in a period the source does not have", () => {
    expect(compare([["e1", "d1"]], [["e1", "d1"], ["e9", "d3"]])).toEqual([row("d1", 1, 1, 0, 0, 0), row("d3", 0, 1, 0, 1, 0)]);
  });

  test("a key whose period changed is missing in one period and extra in the other", () => {
    expect(compare([["e1", "d2"]], [["e1", "d1"]])).toEqual([row("d1", 0, 1, 0, 1, 0), row("d2", 1, 0, 1, 0, 0)]);
  });

  test("returns no rows when both sides are empty", () => {
    expect(compare([], [])).toEqual([]);
  });
});
