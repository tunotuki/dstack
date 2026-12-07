// schema-diff and cost-check ship their comparisons as SQL in references/.
// These tests run that SQL, unedited apart from its placeholders, on SQLite
// with synthetic snapshots and job rows that cover every class. The same
// schema-diff SQL runs on DuckDB against real dbt builds in tests/dbt/scenarios.py.
import { Database } from "bun:sqlite";
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const skills = fileURLToPath(new URL("../plugins/dstack/skills", import.meta.url));
const read = (path) => readFileSync(join(skills, path), "utf8");

function fill(template, values) {
  let sql = template;
  for (const [key, value] of Object.entries(values)) {
    const placeholder = `{{${key}}}`;
    expect(sql.split(placeholder).length).toBe(2);
    sql = sql.replace(placeholder, value);
  }
  expect(sql).not.toContain("{{");
  return sql;
}

// One snapshot row per column, in the shape the snapshot queries return.
function snapshot(rows) {
  return rows
    .map(
      ([table, column, position, type, nullable, partitioning = "NO", clustering = "null"]) =>
        `select '${table}' as table_name, '${column}' as column_name, ${position} as ordinal_position, ` +
        `'${type}' as data_type, '${nullable}' as is_nullable, '${partitioning}' as is_partitioning_column, ` +
        `${clustering} as clustering_ordinal_position`,
    )
    .join("\n  union all\n  ");
}

const before = [
  ["orders", "order_id", 1, "STRING", "NO"],
  ["orders", "customer_id", 2, "STRING", "YES"],
  ["orders", "order_date", 3, "DATE", "NO", "YES"],
  ["orders", "region", 4, "STRING", "YES", "NO", 1],
  ["orders", "amount", 5, "INT64", "NO"],
  ["orders", "note", 6, "STRING", "YES"],
  ["orders", "channel", 7, "STRING", "YES"],
  ["legacy_orders", "order_id", 1, "STRING", "NO"],
  ["customers", "customer_id", 1, "STRING", "NO"],
];

const after = [
  ["orders", "order_id", 1, "STRING", "NO", "NO", 1],
  ["orders", "buyer_id", 2, "STRING", "YES"],
  ["orders", "order_date", 3, "DATE", "YES", "NO"],
  ["orders", "region", 4, "STRING", "YES", "NO", 2],
  ["orders", "amount", 5, "NUMERIC", "NO"],
  ["orders", "channel", 6, "STRING", "YES"],
  ["orders", "note", 7, "STRING", "NO"],
  ["customers", "customer_id", 1, "STRING", "NO"],
  ["refunds", "refund_id", 1, "STRING", "NO"],
];

const diffSql = read("schema-diff/references/schema-diff.sql");
const diff = (a, b) => new Database(":memory:").query(fill(diffSql, { before: snapshot(a), after: snapshot(b) })).all();
const compact = (rows) => rows.map((r) => [r.table_name, r.column_name, r.change, r.impact]);

describe("schema-diff.sql", () => {
  test("names every difference with its impact", () => {
    expect(compact(diff(before, after))).toEqual([
      ["legacy_orders", null, "table_removed", "breaks_readers"],
      ["orders", "amount", "type_changed", "breaks_readers"],
      ["orders", "buyer_id", "column_added", "additive"],
      ["orders", "channel", "position_changed", "breaks_positional"],
      ["orders", "customer_id", "column_removed", "breaks_readers"],
      ["orders", "note", "became_required", "breaks_writers"],
      ["orders", "note", "position_changed", "breaks_positional"],
      ["orders", "order_date", "became_nullable", "breaks_readers"],
      ["orders", "order_date", "partitioning_changed", "changes_cost"],
      ["orders", "order_id", "clustering_changed", "changes_cost"],
      ["orders", "region", "clustering_changed", "changes_cost"],
      ["refunds", null, "table_added", "additive"],
    ]);
  });

  test("carries the type and nullability of both sides", () => {
    const rows = diff(before, after);
    const amount = rows.find((r) => r.column_name === "amount");
    expect([amount.data_type_before, amount.data_type_after]).toEqual(["INT64", "NUMERIC"]);
    const orderDate = rows.find((r) => r.change === "became_nullable");
    expect([orderDate.nullable_before, orderDate.nullable_after]).toEqual(["NO", "YES"]);
  });

  test("a removed or added column does not count as moving the others", () => {
    const rows = diff(before, after).filter((r) => r.change === "position_changed");
    // customer_id left position 2 and buyer_id took it. Only the swap of note and channel is a move.
    expect(rows.map((r) => r.column_name)).toEqual(["channel", "note"]);
  });

  test("returns nothing for identical schemas", () => {
    expect(diff(before, before)).toEqual([]);
  });

  test("swapping the sides mirrors each change", () => {
    const mirrored = Object.fromEntries(diff(after, before).map((r) => [`${r.table_name}.${r.column_name}.${r.change}`, r.impact]));
    expect(mirrored["legacy_orders.null.table_added"]).toBe("additive");
    expect(mirrored["refunds.null.table_removed"]).toBe("breaks_readers");
    expect(mirrored["orders.customer_id.column_added"]).toBe("additive");
    expect(mirrored["orders.buyer_id.column_removed"]).toBe("breaks_readers");
    expect(mirrored["orders.note.became_nullable"]).toBe("breaks_readers");
    expect(mirrored["orders.order_date.became_required"]).toBe("breaks_writers");
  });

  test("SKILL.md's table lists exactly the changes and impacts the SQL returns", () => {
    const sqlChanges = new Set([...diffSql.matchAll(/'([a-z_]+)'(?: as change)?, '([a-z_]+)'(?: as impact)?\n/g)].map((m) => `${m[1]} ${m[2]}`));
    const skill = read("schema-diff/SKILL.md");
    const documented = new Set();
    for (const m of skill.matchAll(/^\| (`[a-z_]+`(?:, `[a-z_]+`)*) \| `([a-z_]+)` \|/gm)) {
      for (const change of m[1].matchAll(/`([a-z_]+)`/g)) documented.add(`${change[1]} ${m[2]}`);
    }
    expect(sqlChanges.size).toBe(10);
    expect([...documented].sort()).toEqual([...sqlChanges].sort());
  });
});

const estimateSql = read("cost-check/references/compare-estimate.sql");

function compareEstimates(estimates, actuals, tolerance = "0.1") {
  const select = (rows, columns) =>
    rows.map((row) => `select ${row.map((v, i) => `${typeof v === "string" ? `'${v}'` : v} as ${columns[i]}`).join(", ")}`).join(" union all ");
  return new Database(":memory:")
    .query(
      fill(estimateSql, {
        estimates: select(estimates, ["label", "estimated_bytes"]),
        actuals: select(actuals, ["label", "bytes_processed", "bytes_billed", "cache_hit"]),
        tolerance,
      }),
    )
    .all();
}

const MB = 1024 * 1024;
const estimates = [
  ["daily_revenue", 500 * MB],
  ["clustered_scan", 800 * MB],
  ["grew_overnight", 100 * MB],
  ["cached", 300 * MB],
  ["never_ran", 50 * MB],
  ["small_lookup", 1 * MB],
];
const actuals = [
  ["daily_revenue", 520 * MB, 520 * MB, 0],
  ["clustered_scan", 90 * MB, 90 * MB, 0],
  ["grew_overnight", 150 * MB, 150 * MB, 0],
  ["cached", 0, 0, 1],
  ["unplanned", 40 * MB, 40 * MB, 0],
  ["small_lookup", 1 * MB, 10 * MB, 0],
];

describe("compare-estimate.sql", () => {
  test("puts each label in its class", () => {
    const rows = Object.fromEntries(compareEstimates(estimates, actuals).map((r) => [r.label, r.result]));
    expect(rows).toEqual({
      cached: "cache_hit",
      clustered_scan: "below_estimate",
      daily_revenue: "as_estimated",
      grew_overnight: "above_estimate",
      never_ran: "not_run",
      small_lookup: "as_estimated",
      unplanned: "not_estimated",
    });
  });

  test("the tolerance is a fraction of the estimate", () => {
    const strict = Object.fromEntries(compareEstimates(estimates, actuals, "0.01").map((r) => [r.label, r.result]));
    expect(strict.daily_revenue).toBe("above_estimate");
    const loose = Object.fromEntries(compareEstimates(estimates, actuals, "0.9").map((r) => [r.label, r.result]));
    expect(loose.clustered_scan).toBe("as_estimated");
  });

  test("the tolerance bounds the estimate on both sides", () => {
    const edges = compareEstimates(
      [["low_in", 1000], ["low_out", 1000], ["high_in", 1000], ["high_out", 1000]],
      [["low_in", 905, 905, 0], ["low_out", 895, 895, 0], ["high_in", 1095, 1095, 0], ["high_out", 1105, 1105, 0]],
    );
    expect(Object.fromEntries(edges.map((r) => [r.label, r.result]))).toEqual({
      high_in: "as_estimated",
      high_out: "above_estimate",
      low_in: "as_estimated",
      low_out: "below_estimate",
    });
  });

  test("a missing byte count is bytes_unknown, never as_estimated", () => {
    const rows = compareEstimates(
      [["running", 500 * MB], ["row_policy", 500 * MB], ["no_dry_run_bytes", null], ["cached_running", 300 * MB]],
      [["running", null, null, 0], ["row_policy", null, 10 * MB, 0], ["no_dry_run_bytes", 400 * MB, 400 * MB, 0], ["cached_running", null, null, null]],
    );
    expect(Object.fromEntries(rows.map((r) => [r.label, r.result]))).toEqual({
      cached_running: "bytes_unknown",
      no_dry_run_bytes: "bytes_unknown",
      row_policy: "bytes_unknown",
      running: "bytes_unknown",
    });
  });

  test("a cache hit with no byte count is cache_hit, not bytes_unknown", () => {
    const rows = compareEstimates([["cached_null", 300 * MB]], [["cached_null", null, null, 1]]);
    expect(rows.map((r) => r.result)).toEqual(["cache_hit"]);
  });

  test("reports the bytes billed beyond those processed", () => {
    const rows = Object.fromEntries(compareEstimates(estimates, actuals).map((r) => [r.label, r.billed_over_processed]));
    expect(rows.small_lookup).toBe(9 * MB);
    expect(rows.daily_revenue).toBe(0);
    expect(rows.never_ran).toBeNull();
  });

  test("SKILL.md's table lists exactly the classes the SQL returns", () => {
    const sqlClasses = new Set([...estimateSql.matchAll(/then '([a-z_]+)'|else '([a-z_]+)'/g)].map((m) => m[1] ?? m[2]));
    const documented = new Set([...read("cost-check/SKILL.md").matchAll(/^\| `([a-z_]+)` \|/gm)].map((m) => m[1]));
    expect(sqlClasses.size).toBe(7);
    expect([...documented].sort()).toEqual([...sqlClasses].sort());
  });
});
