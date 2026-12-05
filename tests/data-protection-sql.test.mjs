// data-protection ships erasure-proof.sql in references/. These tests run it,
// unedited apart from its placeholder, on SQLite with synthetic tables. The
// same SQL runs on DuckDB against real dbt builds in
// tests/dbt/protect_scenarios.py and on BigQuery in the sandbox run.
import { Database } from "bun:sqlite";
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const skills = fileURLToPath(new URL("../plugins/dstack/skills", import.meta.url));
const template = readFileSync(join(skills, "data-protection/references/erasure-proof.sql"), "utf8");

function proof(tables, erased) {
  const db = new Database(":memory:");
  for (const [name, keys] of Object.entries(tables)) {
    db.run(`create table ${name} (customer_id text)`);
    for (const key of keys) db.run(`insert into ${name} values (?)`, [key]);
  }
  const keys = erased.map((k) => `'${k}'`).join(", ");
  const remaining = Object.keys(tables)
    .map((name) => `select '${name}' as table_name, count(*) as remaining_rows from ${name} where customer_id in (${keys})`)
    .join("\n  union all\n  ");
  expect(template.split("{{remaining}}").length).toBe(2);
  const sql = template.replace("{{remaining}}", remaining);
  expect(sql).not.toMatch(/\{\{\w+\}\}/);
  return db.query(sql).all();
}

describe("data-protection erasure-proof.sql", () => {
  test("passes every table that holds no row for the erased keys", () => {
    expect(proof({ customers: ["c1", "c3"], orders: ["c1"] }, ["c2"])).toEqual([
      { table_name: "customers", remaining_rows: 0, ok: 1 },
      { table_name: "orders", remaining_rows: 0, ok: 1 },
    ]);
  });

  test("names each table that still holds the person, with its count", () => {
    expect(proof({ fct_orders: ["c2", "c2", "c1"], snap_customers: ["c2"], stg_customers: ["c1"] }, ["c2"])).toEqual([
      { table_name: "fct_orders", remaining_rows: 2, ok: 0 },
      { table_name: "snap_customers", remaining_rows: 1, ok: 0 },
      { table_name: "stg_customers", remaining_rows: 0, ok: 1 },
    ]);
  });

  test("counts every erased key, and an empty table passes", () => {
    expect(proof({ events: ["c2", "c4", "c5"], empty: [] }, ["c2", "c4"])).toEqual([
      { table_name: "empty", remaining_rows: 0, ok: 1 },
      { table_name: "events", remaining_rows: 2, ok: 0 },
    ]);
  });
});
