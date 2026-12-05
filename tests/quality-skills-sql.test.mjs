// quality-watch, sql-unslop, and incident-triage ship their checks as SQL in
// references/. These tests run that SQL, unedited apart from its
// placeholders, on SQLite with synthetic rows that reach every branch. The
// same SQL runs on DuckDB against real dbt builds in tests/dbt/scenarios.py.
import { Database } from "bun:sqlite";
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const skills = fileURLToPath(new URL("../plugins/dstack/skills", import.meta.url));
const read = (path) => readFileSync(join(skills, path), "utf8");

// Placeholders may repeat (same-result.sql names its columns twice); every
// one must be filled.
function fill(template, values) {
  let sql = template;
  for (const [key, value] of Object.entries(values)) {
    const placeholder = `{{${key}}}`;
    expect(sql).toContain(placeholder);
    sql = sql.replaceAll(placeholder, value);
  }
  expect(sql).not.toMatch(/\{\{\w+\}\}/);
  return sql;
}

const run = (template, values) => new Database(":memory:").query(fill(read(template), values)).all();
const one = (template, values) => {
  const rows = run(template, values);
  expect(rows.length).toBe(1);
  return rows[0];
};

// A SELECT over literal rows, as a parenthesized table: rows([["a", 1]], ["id", "amount"]).
function rows(values, names) {
  const selects = values.map(
    (row) => `select ${row.map((v, i) => `${v === null ? "null" : typeof v === "string" ? `'${v}'` : v} as ${names[i]}`).join(", ")}`,
  );
  const body = selects.length ? selects.join(" union all ") : `select ${names.map((n) => `null as ${n}`).join(", ")} where 0`;
  return body;
}
const table = (values, names) => `(${rows(values, names)})`;

describe("quality-watch grain.sql", () => {
  const grain = (ids) => one("quality-watch/references/checks/grain.sql", { table: table(ids.map((id) => [id]), ["id"]), key: "id" });

  test("passes one row per key", () => {
    expect(grain(["a", "b", "c"])).toEqual({ row_count: 3, null_keys: 0, repeated_keys: 0, ok: 1 });
  });
  test("fails a repeated key and counts keys, not rows", () => {
    expect(grain(["a", "a", "a", "b"])).toEqual({ row_count: 4, null_keys: 0, repeated_keys: 1, ok: 0 });
  });
  test("fails a null key", () => {
    expect(grain(["a", null])).toEqual({ row_count: 2, null_keys: 1, repeated_keys: 0, ok: 0 });
  });
  test("fails an empty table", () => {
    expect(grain([])).toEqual({ row_count: 0, null_keys: 0, repeated_keys: 0, ok: 0 });
  });
  test("a composite key built with a null-propagating concatenation fails when one part is null", () => {
    const composite = (pairs) =>
      one("quality-watch/references/checks/grain.sql", {
        table: table(pairs, ["a", "b"]),
        key: "a || '|' || b",
      });
    expect(composite([["x", "1"], ["x", "2"], ["y", "1"]])).toEqual({ row_count: 3, null_keys: 0, repeated_keys: 0, ok: 1 });
    expect(composite([["x", "1"], ["x", null]])).toEqual({ row_count: 2, null_keys: 1, repeated_keys: 0, ok: 0 });
    expect(composite([["x", "1"], ["x", "1"]])).toEqual({ row_count: 2, null_keys: 0, repeated_keys: 1, ok: 0 });
  });
});

describe("quality-watch null-rate.sql", () => {
  const nullRate = (values, max) =>
    one("quality-watch/references/checks/null-rate.sql", {
      table: table(values.map((v) => [v]), ["customer_id"]),
      column: "customer_id",
      max_null_rate: String(max),
    });

  test("passes a share of nulls at the limit", () => {
    expect(nullRate(["a", "b", "c", null], 0.25)).toEqual({ row_count: 4, null_count: 1, null_rate: 0.25, ok: 1 });
  });
  test("fails a share of nulls above the limit", () => {
    expect(nullRate(["a", "b", "c", null], 0.2).ok).toBe(0);
  });
  test("fails an empty table", () => {
    expect(nullRate([], 1)).toEqual({ row_count: 0, null_count: 0, null_rate: null, ok: 0 });
  });
});

describe("quality-watch reconcile.sql", () => {
  const reconcile = (source, target, tolerance = 0) =>
    one("quality-watch/references/checks/reconcile.sql", {
      source: rows(source.map((v) => [v]), ["amount"]),
      target: rows(target.map((v) => [v]), ["amount"]),
      tolerance: String(tolerance),
    });

  test("passes equal totals at different grains", () => {
    expect(reconcile([100, 200, 300], [600])).toEqual({
      source_rows: 3,
      target_rows: 1,
      source_total: 600,
      target_total: 600,
      gap: 0,
      null_amounts: 0,
      ok: 1,
    });
  });
  test("fails a gap and signs it target minus source", () => {
    expect(reconcile([100, 200], [500])).toMatchObject({ gap: 200, ok: 0 });
    expect(reconcile([100, 200], [250])).toMatchObject({ gap: -50, ok: 0 });
  });
  test("accepts a gap within the tolerance and fails one beyond it", () => {
    expect(reconcile([100], [105], 5).ok).toBe(1);
    expect(reconcile([100], [95], 5).ok).toBe(1);
    expect(reconcile([100], [106], 5).ok).toBe(0);
  });
  test("fails a null amount even when the totals match", () => {
    expect(reconcile([100, null], [100])).toMatchObject({ gap: 0, null_amounts: 1, ok: 0 });
    expect(reconcile([100], [100, null])).toMatchObject({ null_amounts: 1, ok: 0 });
  });
  test("fails when either side is empty", () => {
    expect(reconcile([], [])).toMatchObject({ gap: 0, ok: 0 });
    expect(reconcile([0], [])).toMatchObject({ gap: 0, ok: 0 });
  });
});

describe("quality-watch freshness.sql", () => {
  const freshness = (source, target) =>
    one("quality-watch/references/checks/freshness.sql", {
      source: rows(source, ["period", "amount"]),
      target: rows(target, ["period", "amount"]),
      tolerance: "0",
    });
  const source = [
    ["2026-03-01", 100],
    ["2026-03-02", 40],
    ["2026-03-02", 60],
  ];

  test("passes when the target's newest period holds the source's amount", () => {
    expect(freshness(source, [["2026-03-01", 100], ["2026-03-02", 100]])).toEqual({
      source_newest: "2026-03-02",
      target_newest: "2026-03-02",
      source_amount_in_newest: 100,
      target_rows_in_newest: 1,
      target_amount_in_newest: 100,
      ok: 1,
    });
  });
  test("fails a target that lacks the newest period", () => {
    expect(freshness(source, [["2026-03-01", 100]])).toMatchObject({ target_newest: "2026-03-01", ok: 0 });
  });
  test("fails a newest period that holds only part of its amount", () => {
    expect(freshness(source, [["2026-03-02", 40]])).toMatchObject({ target_amount_in_newest: 40, ok: 0 });
  });
  test("fails a target newer than its source", () => {
    expect(freshness(source, [["2026-03-02", 100], ["2026-03-03", 5]]).ok).toBe(0);
  });
  test("fails an empty source", () => {
    expect(freshness([], [["2026-03-02", 100]]).ok).toBe(0);
  });
});

describe("quality-watch age.sql", () => {
  const age = (newest) =>
    one("quality-watch/references/checks/age.sql", { newest: rows(newest, ["newest_at", "age_minutes"]), max_age_minutes: "180" });

  test("passes a newest load younger than the threshold", () => {
    expect(age([["2026-03-02 10:00:00", 25]])).toEqual({
      newest_at: "2026-03-02 10:00:00",
      age_minutes: 25,
      max_age_minutes: 180,
      ok: 1,
    });
  });
  test("passes a load exactly at the threshold", () => {
    expect(age([["2026-03-02 10:00:00", 180]]).ok).toBe(1);
  });
  test("fails a newest load older than the threshold", () => {
    expect(age([["2026-03-02 05:00:00", 319]])).toMatchObject({ age_minutes: 319, ok: 0 });
  });
  test("fails an empty source, whose max() is null", () => {
    expect(age([[null, null]])).toMatchObject({ newest_at: null, ok: 0 });
  });
});

describe("quality-watch volume.sql", () => {
  const volume = (counts, extra = {}) =>
    one("quality-watch/references/checks/volume.sql", {
      counts: rows(counts, ["period", "row_count"]),
      period: "'2026-03-09'",
      baseline_periods: "7",
      min_ratio: "0.5",
      max_ratio: "1.5",
      ...extra,
    });
  const week = ["01", "02", "03", "04", "05", "06", "07", "08"].map((d) => [`2026-03-${d}`, 48]);

  test("passes a period inside the band", () => {
    expect(volume([...week, ["2026-03-09", 50]])).toEqual({ period: "2026-03-09", row_count: 50, avg_rows: 48, periods: 7, ok: 1 });
  });
  test("averages only the baseline_periods periods before the judged one", () => {
    expect(volume([["2026-02-20", 1000], ...week, ["2026-03-09", 48]])).toMatchObject({ avg_rows: 48, periods: 7, ok: 1 });
  });
  test("ignores periods after the judged one", () => {
    expect(volume([...week, ["2026-03-09", 48], ["2026-03-10", 3]])).toMatchObject({ row_count: 48, ok: 1 });
  });
  test("the bounds are inclusive", () => {
    expect(volume([...week, ["2026-03-09", 24]]).ok).toBe(1);
    expect(volume([...week, ["2026-03-09", 72]]).ok).toBe(1);
  });
  test("fails a partial period", () => {
    expect(volume([...week, ["2026-03-09", 20]])).toMatchObject({ row_count: 20, ok: 0 });
  });
  test("fails a doubled period", () => {
    expect(volume([...week, ["2026-03-09", 96]])).toMatchObject({ row_count: 96, ok: 0 });
  });
  test("fails a judged period with no rows, which counts 0", () => {
    expect(volume(week)).toMatchObject({ row_count: 0, ok: 0 });
  });
  test("fails a baseline with fewer periods than asked", () => {
    expect(volume([...week.slice(3), ["2026-03-09", 48]])).toMatchObject({ periods: 5, ok: 0 });
  });
  test("fails an empty source", () => {
    expect(volume([]).ok).toBe(0);
  });
  test("a gap in a long history is filled by an older period and passes", () => {
    const older = ["24", "25", "26", "27", "28"].map((d) => [`2026-02-${d}`, 48]);
    const gapped = week.filter(([d]) => d !== "2026-03-06");
    expect(volume([...older, ...gapped, ["2026-03-09", 48]])).toMatchObject({ avg_rows: 48, periods: 7, ok: 1 });
  });
  test("a calendar that counts the missing period as 0 lowers the average", () => {
    const calendar = week.map(([d, n]) => [d, d === "2026-03-06" ? 0 : n]);
    const judged = volume([...calendar, ["2026-03-09", 48]]);
    expect(judged).toMatchObject({ periods: 7, ok: 1 });
    expect(judged.avg_rows).toBeCloseTo(288 / 7);
    expect(volume([...calendar, ["2026-03-09", 62]])).toMatchObject({ periods: 7, ok: 0 });
  });
});

describe("quality-watch accepted-range.sql", () => {
  const range = (values) =>
    one("quality-watch/references/checks/accepted-range.sql", {
      values: rows(values.map((v) => [v]), ["value"]),
      low: "0",
      high: "10000",
      max_bad_rows: "0",
    });

  test("passes values inside the range, bounds included", () => {
    expect(range([0, 50, 10000])).toEqual({ row_count: 3, null_values: 0, out_of_range: 0, ok: 1 });
  });
  test("fails a value below or above the range", () => {
    expect(range([50, -500])).toMatchObject({ out_of_range: 1, ok: 0 });
    expect(range([50, 10001])).toMatchObject({ out_of_range: 1, ok: 0 });
  });
  test("counts a null in null_values, not out_of_range", () => {
    expect(range([50, null])).toEqual({ row_count: 2, null_values: 1, out_of_range: 0, ok: 1 });
  });
  test("fails an empty input", () => {
    expect(range([])).toEqual({ row_count: 0, null_values: 0, out_of_range: 0, ok: 0 });
  });
});

describe("sql-unslop same-result.sql", () => {
  const same = (before, after) =>
    one("sql-unslop/references/same-result.sql", {
      before: rows(before, ["customer_id", "shipping"]),
      after: rows(after, ["customer_id", "shipping"]),
      columns: "customer_id, shipping",
    });

  test("passes the same rows in another order", () => {
    expect(same([["c1", 500], ["c2", 800]], [["c2", 800], ["c1", 500]])).toEqual({
      before_rows: 2,
      after_rows: 2,
      rows_only_in_before: 0,
      rows_only_in_after: 0,
      ok: 1,
    });
  });
  test("counts duplicates, so a deleted DISTINCT is caught", () => {
    expect(same([["c1", 500]], [["c1", 500], ["c1", 500]])).toMatchObject({ rows_only_in_after: 1, ok: 0 });
    expect(same([["c1", 500], ["c1", 500]], [["c1", 500]])).toMatchObject({ rows_only_in_before: 1, ok: 0 });
  });
  test("counts a changed value on both sides", () => {
    expect(same([["c1", 500], ["c2", 800]], [["c1", 500], ["c2", 1000]])).toMatchObject({
      rows_only_in_before: 1,
      rows_only_in_after: 1,
      ok: 0,
    });
  });
  test("treats a null as equal to a null", () => {
    expect(same([["c1", null]], [["c1", null]]).ok).toBe(1);
    expect(same([["c1", null]], [["c1", 0]]).ok).toBe(0);
  });
  test("fails when the queries return no rows", () => {
    expect(same([], []).ok).toBe(0);
  });
});

describe("incident-triage layer-bisect.sql", () => {
  const bisect = (amounts, tolerance = 0) =>
    run("incident-triage/references/layer-bisect.sql", {
      layers: amounts
        .map((amount, i) => `select ${i + 1} as step, 'layer${i + 1}' as layer, ${amount === null ? "null" : amount} as amount`)
        .join(" union all "),
      tolerance: String(tolerance),
    }).map((r) => [r.layer, r.gap, r.diverges, r.first_divergence]);

  test("marks only the first diverging layer, even when a later one diverges too", () => {
    expect(bisect([7100, 7100, 8700, 8700, 9000])).toEqual([
      ["layer1", null, 0, 0],
      ["layer2", 0, 0, 0],
      ["layer3", 1600, 1, 1],
      ["layer4", 0, 0, 0],
      ["layer5", 300, 1, 0],
    ]);
  });
  test("reports no divergence when every layer agrees", () => {
    expect(bisect([10, 10, 10]).map((r) => r[3])).toEqual([0, 0, 0]);
  });
  test("treats a layer with no rows for the slice as a divergence", () => {
    expect(bisect([10, null, 10]).map((r) => r.slice(2))).toEqual([
      [0, 0],
      [1, 1],
      [1, 0],
    ]);
  });
  test("accepts a gap within the tolerance", () => {
    expect(bisect([100, 103, 110], 5).map((r) => r.slice(2))).toEqual([
      [0, 0],
      [0, 0],
      [1, 1],
    ]);
  });
  test("orders by step, not by the order of the union", () => {
    const rows = run("incident-triage/references/layer-bisect.sql", {
      layers: "select 2 as step, 'b' as layer, 5 as amount union all select 1, 'a', 4",
      tolerance: "0",
    });
    expect(rows.map((r) => [r.layer, r.first_divergence])).toEqual([
      ["a", 0],
      ["b", 1],
    ]);
  });
});

describe("sql-reviewer agent", () => {
  const agent = readFileSync(fileURLToPath(new URL("../plugins/dstack/agents/sql-reviewer.md", import.meta.url)), "utf8");

  test("keeps only findings a query proved", () => {
    expect(agent).toContain("I report a finding only after a query proves it.");
    expect(agent).toContain("Reading the SQL and being sure is not proof.");
  });
  test("is read-only", () => {
    expect(agent).toContain("I never edit a file, never write to a warehouse table outside that schema, and never fix what I find.");
  });
});
