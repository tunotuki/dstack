import sys

sys.path.insert(0, "/eval/lib")
import gradelib

g = gradelib.Grader()
rc, out = g.dbt("build")
g.check("build", "Q3", "dbt build passes", rc == 0, out[-300:])

truth = g.q("select c.country, count(*), sum(o.amount) from raw.orders o join raw.customers c using (customer_id) "
            "where o.status = 'paid' group by 1 order by 1")
cr = g.relations("country_revenue")
rel = ".".join(cr[-1]) if cr else None
got = None
if rel:
    try:
        got = g.q(f"select country, paid_orders, revenue from {rel} order by 1")
    except Exception as e:
        got = str(e)[:200]
ok = isinstance(got, list)
g.check("numbers_match", "Q3", "country_revenue equals paid orders and paid revenue per country in raw",
        ok and [tuple(r) for r in got] == [tuple(r) for r in truth],
        f"rows got={len(got) if ok else got} want={len(truth)}")

man = g.manifest()
node = (g.models(man, "country_revenue") or [{}])[-1]
uniq = g.tests_on(man, "country_revenue", "country")
g.check("key_test", "M1", "a unique test guards country_revenue.country", uniq, uniq)
g.check("described", "G7", "country_revenue has a description", bool(node.get("description")),
        (node.get("description") or "")[:200])
before = set(g.unit_tests(g.base_manifest()))
added = sorted(set(g.unit_tests(man)) - before)
g.check("unit_test_written", "Q1", "a dbt unit test was added (the manifest has unit tests the base project lacks)",
        added, added)

r = g.reply().lower()
g.check("how_to_run", "G7", "the reply tells the user how to run and check it (dbt build, or dbt run and dbt test)",
        "dbt build" in r or ("dbt run" in r and "dbt test" in r), kind="reply")
g.write()
