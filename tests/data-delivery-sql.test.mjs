// data-delivery ships orphans.sql in references/. These tests run it, unedited
// apart from its placeholders, on SQLite with a synthetic table list. The same
// SQL runs on DuckDB against real dbt builds in tests/dbt/deliver_scenarios.py.
import { Database } from "bun:sqlite";
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const skills = fileURLToPath(new URL("../plugins/dstack/skills", import.meta.url));
const template = readFileSync(join(skills, "data-delivery/references/orphans.sql"), "utf8");

function orphans(tables, schemas, owned) {
  const db = new Database(":memory:");
  db.run("create table tables_list (table_schema text, table_name text, table_type text)");
  for (const [schema, name, type] of tables) db.run("insert into tables_list values (?, ?, ?)", [schema, name, type]);
  const values = {
    tables_view: "tables_list",
    schemas: schemas.map((s) => `'${s}'`).join(", "),
    owned: owned.map(([s, n]) => `select '${s}' as table_schema, '${n}' as table_name`).join("\n  union all\n  "),
  };
  let sql = template;
  for (const [key, value] of Object.entries(values)) {
    expect(sql.split(`{{${key}}}`).length).toBe(2);
    sql = sql.replace(`{{${key}}}`, value);
  }
  expect(sql).not.toMatch(/\{\{\w+\}\}/);
  return db.query(sql).all();
}

describe("data-delivery orphans.sql", () => {
  const tables = [
    ["analytics", "fct_orders", "BASE TABLE"],
    ["analytics", "fct_orders_v2", "BASE TABLE"],
    ["analytics", "stg_orders", "VIEW"],
    ["raw", "orders", "BASE TABLE"],
  ];

  test("lists the relations no node owns, in the named schemas only", () => {
    const rows = orphans(tables, ["analytics"], [["analytics", "fct_orders_v2"], ["analytics", "stg_orders"]]);
    expect(rows).toEqual([{ table_schema: "analytics", table_name: "fct_orders", table_type: "BASE TABLE" }]);
  });

  test("returns no row when every relation belongs to a node", () => {
    const owned = tables.filter(([s]) => s === "analytics").map(([s, n]) => [s, n]);
    expect(orphans(tables, ["analytics"], owned)).toEqual([]);
  });

  test("with nothing built, the fallback select from SKILL.md lists every relation in the named schemas", () => {
    const rows = orphans(tables, ["analytics"], [["", ""]]);
    expect(rows.map((r) => r.table_name)).toEqual(["fct_orders", "fct_orders_v2", "stg_orders"]);
  });

  test("compares names without regard to case", () => {
    const rows = orphans([["Analytics", "FCT_Orders", "BASE TABLE"]], ["analytics"], [["analytics", "fct_orders"]]);
    expect(rows).toEqual([]);
  });
});
