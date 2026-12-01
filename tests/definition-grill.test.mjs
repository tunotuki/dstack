// definition-grill settles two conflicting metric definitions with rows, using
// the SQL it ships in references/. These tests run that SQL, unedited apart
// from the two placeholders, on a synthetic shop where a finance model and a
// sales model both call their output revenue (tests/fixtures/conflicting-revenue).
import { Database } from "bun:sqlite";
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const repoRoot = fileURLToPath(new URL("..", import.meta.url));
const fixture = join(repoRoot, "tests/fixtures/conflicting-revenue");
const skill = join(repoRoot, "plugins/dstack/skills/definition-grill");
const read = (path) => readFileSync(path, "utf8");

const checkKeys = read(join(skill, "references/check-keys.sql"));
const compare = read(join(skill, "references/compare-definitions.sql"));
const finance = read(join(fixture, "lowered/finance.sql"));
const sales = read(join(fixture, "lowered/sales.sql"));

function shop() {
  const db = new Database(":memory:");
  db.run(read(join(fixture, "seed.sql")));
  return db;
}

function fill(template, a, b) {
  expect(template.split("{{definition_a}}").length).toBe(2);
  expect(template.split("{{definition_b}}").length).toBe(2);
  const sql = template.replace("{{definition_a}}", a).replace("{{definition_b}}", b);
  expect(sql).not.toContain("{{");
  return sql;
}

// compare-definitions.md says to list one class's rows by replacing the final
// SELECT; this does that and returns each key's class.
function classes(db, a, b) {
  const sql = fill(compare, a, b);
  const head = sql.slice(0, sql.lastIndexOf("\nselect\n"));
  return Object.fromEntries(
    db
      .query(`${head}\nselect metric_key, difference from compared order by metric_key`)
      .all()
      .map((row) => [row.metric_key, row.difference]),
  );
}

describe("definition-grill comparison on conflicting revenue definitions", () => {
  test("each lowered definition sums back to its own model's output", () => {
    const db = shop();
    for (const [lowered, model] of [
      [finance, "finance_daily_revenue.sql"],
      [sales, "sales_daily_revenue.sql"],
    ]) {
      const fromLowered = db
        .query(`select period as revenue_date, sum(amount) as revenue from (${lowered}) group by period order by period`)
        .all();
      const fromModel = db.query(`select * from (${read(join(fixture, "models", model))}) order by revenue_date`).all();
      expect(fromLowered).toEqual(fromModel);
    }
  });

  test("check-keys finds no duplicate or null key in either lowered definition", () => {
    expect(shop().query(fill(checkKeys, finance, sales)).all()).toEqual([]);
  });

  test("check-keys reports a key that a fan-out duplicated, and a null key", () => {
    const fannedOut = `${finance} union all select 'o01', '2026-01-05', 1000`;
    const nullKey = `${sales} union all select null, '2026-01-11', 50`;
    expect(shop().query(fill(checkKeys, fannedOut, nullKey)).all()).toEqual([
      { side: "a", metric_key: "o01", row_count: 2 },
      { side: "b", metric_key: null, row_count: 1 },
    ]);
  });

  test("compare-definitions puts each difference in its class with rows and amounts", () => {
    expect(shop().query(fill(compare, finance, sales)).all()).toEqual([
      { difference: "amount_differs", row_count: 2, amount_a: 2500, amount_b: 4500, amount_gap: -2000 },
      { difference: "only_in_a", row_count: 1, amount_a: 600, amount_b: 0, amount_gap: 600 },
      { difference: "only_in_b", row_count: 2, amount_a: 0, amount_b: 1100, amount_gap: -1100 },
      { difference: "period_differs", row_count: 2, amount_a: 3200, amount_b: 3200, amount_gap: 0 },
      { difference: "same", row_count: 2, amount_a: 1800, amount_b: 1800, amount_gap: 0 },
    ]);
  });

  test("listing a class names the orders that the fixture built for that case", () => {
    expect(classes(shop(), finance, sales)).toEqual({
      o01: "same",
      o02: "period_differs",
      o03: "amount_differs",
      o04: "amount_differs",
      o05: "only_in_b",
      o07: "only_in_b",
      o08: "period_differs",
      o09: "same",
      o10: "only_in_a",
    });
  });

  test("the gaps sum to the difference between the two totals", () => {
    const db = shop();
    const total = (lowered) => db.query(`select sum(amount) as total from (${lowered})`).get().total;
    const gaps = db.query(fill(compare, finance, sales)).all().reduce((sum, row) => sum + row.amount_gap, 0);
    expect(gaps).toBe(total(finance) - total(sales));
  });

  test("swapping the sides mirrors the classes", () => {
    const db = shop();
    const swapped = Object.fromEntries(db.query(fill(compare, sales, finance)).all().map((r) => [r.difference, r]));
    expect(swapped.only_in_a).toEqual({ difference: "only_in_a", row_count: 2, amount_a: 1100, amount_b: 0, amount_gap: 1100 });
    expect(swapped.only_in_b).toEqual({ difference: "only_in_b", row_count: 1, amount_a: 0, amount_b: 600, amount_gap: -600 });
  });

  // The skill shows a worked comparison; it must be the one this fixture produces.
  test("the worked example in SKILL.md matches the fixture's comparison", () => {
    const rows = Object.fromEntries(shop().query(fill(compare, finance, sales)).all().map((r) => [r.difference, r]));
    const example = read(join(skill, "SKILL.md"));
    const shown = [...example.matchAll(/^\| (only_in_a|only_in_b|amount_differs|period_differs) +\| (-?\d+) +\| (-?\d+) +\| (-?\d+) +\| (-?\d+) +\|/gm)];
    expect(shown.length).toBe(4);
    for (const [, difference, count, a, b, gap] of shown) {
      const row = rows[difference];
      expect([row.row_count, row.amount_a, row.amount_b, row.amount_gap]).toEqual([count, a, b, gap].map(Number));
    }
    const db = shop();
    for (const [side, lowered] of [["A", finance], ["B", sales]]) {
      const { total, orders } = db.query(`select sum(amount) as total, count(*) as orders from (${lowered})`).get();
      expect(example).toContain(`Definition ${side} `);
      expect(example).toMatch(new RegExp(`Definition ${side} \\([^)]*\\): ${total} across ${orders} orders\\.`));
    }
  });
});
