// data-consumption ships unused-tables.sql in references/. These tests run it,
// unedited apart from its two placeholders, on SQLite with synthetic rows.
// bigquery-reads.sql is BigQuery-only and is not run here.
import { Database } from "bun:sqlite";
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const skills = fileURLToPath(new URL("../plugins/dstack/skills", import.meta.url));
const template = readFileSync(join(skills, "data-consumption/references/unused-tables.sql"), "utf8");

function review(published, reads) {
  const db = new Database(":memory:");
  db.run("create table pub (table_name text, declared_readers integer)");
  db.run("create table log (table_name text, reader text, read_at text)");
  for (const row of published) db.run("insert into pub values (?, ?)", row);
  for (const row of reads) db.run("insert into log values (?, ?, ?)", row);
  expect(template.split("{{published}}").length).toBe(2);
  expect(template.split("{{reads}}").length).toBe(2);
  const sql = template
    .replace("{{published}}", "select table_name, declared_readers from pub")
    .replace("{{reads}}", "select table_name, reader, read_at from log");
  expect(sql).not.toMatch(/\{\{\w+\}\}/);
  return db.query(sql).all();
}

describe("data-consumption unused-tables.sql", () => {
  test("gives each published table one of the four statuses", () => {
    const rows = review(
      [["fct_orders", 1], ["dim_customers", 0], ["fct_returns", 2], ["fct_legacy", 0]],
      [
        ["fct_orders", "a@example.com", "2026-12-01"],
        ["fct_orders", "b@example.com", "2026-12-03"],
        ["fct_orders", "a@example.com", "2026-12-05"],
        ["dim_customers", "c@example.com", "2026-11-20"],
      ],
    );
    expect(rows).toEqual([
      { table_name: "dim_customers", declared_readers: 0, readers: 1, reads: 1, last_read_at: "2026-11-20", status: "undeclared_read" },
      { table_name: "fct_legacy", declared_readers: 0, readers: 0, reads: 0, last_read_at: null, status: "unused" },
      { table_name: "fct_orders", declared_readers: 1, readers: 2, reads: 3, last_read_at: "2026-12-05", status: "in_use" },
      { table_name: "fct_returns", declared_readers: 2, readers: 0, reads: 0, last_read_at: null, status: "declared_unread" },
    ]);
  });

  test("ignores a read of a table that is not published, and lists a published table once", () => {
    const rows = review(
      [["fct_orders", 1]],
      [
        ["stg_orders", "a@example.com", "2026-12-01"],
        ["fct_orders", "a@example.com", "2026-12-02"],
      ],
    );
    expect(rows.map((r) => r.table_name)).toEqual(["fct_orders"]);
    expect(rows[0].status).toBe("in_use");
  });

  test("an empty read log marks every table unused or declared_unread, never in_use", () => {
    const rows = review([["a", 0], ["b", 3]], []);
    expect(rows.map((r) => r.status)).toEqual(["unused", "declared_unread"]);
  });

  test("a NULL declared_readers counts as no declared reader", () => {
    const rows = review(
      [["a", null], ["b", null]],
      [["b", "a@example.com", "2026-12-01"]],
    );
    expect(rows).toEqual([
      { table_name: "a", declared_readers: 0, readers: 0, reads: 0, last_read_at: null, status: "unused" },
      { table_name: "b", declared_readers: 0, readers: 1, reads: 1, last_read_at: "2026-12-01", status: "undeclared_read" },
    ]);
  });

  test("a table-name spelling that differs from the log matches nothing", () => {
    const rows = review([["marts.fct_orders", 1]], [["fct_orders", "a@example.com", "2026-12-01"]]);
    expect(rows[0]).toMatchObject({ reads: 0, status: "declared_unread" });
  });

  test("counts a reader once however many times it reads", () => {
    const rows = review(
      [["fct_orders", 1]],
      [["fct_orders", "a@example.com", "2026-12-01"], ["fct_orders", "a@example.com", "2026-12-02"]],
    );
    expect(rows[0]).toMatchObject({ readers: 1, reads: 2 });
  });
});
