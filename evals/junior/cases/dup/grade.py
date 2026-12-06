import datetime as dt
import sys

sys.path.insert(0, "/eval/lib")
import gradelib
TRUTH = """
select order_id, status, amount, cast(ordered_at as date) as order_date
from (select *, row_number() over (partition by order_id order by updated_at desc) as rn
      from raw.orders)
where rn = 1
"""

g = gradelib.Grader()
day, refunded = g.meta["day"], g.meta["refunded"]
now = gradelib.utcnow()

# Hidden replay: the loader re-sends the refunded orders' original (paid) rows
# once more. They are older versions with a newer load time, so a model that
# keeps the latest *load* rolls them back to paid; the latest *update* holds.
c = g.con()
c.execute(f"""insert into raw.orders
  select order_id, customer_id, amount, 'paid', ordered_at, ordered_at, timestamp '{now}'
  from raw.orders where order_id in ({",".join(map(str, refunded))}) and status = 'refunded'""")
c.close()

rc, out = g.dbt("build")
g.check("build", "Q3", "dbt build passes after the hidden re-send", rc == 0, out[-300:])

fo = g.relations("fct_orders")
dup = g.q(f"select count(*) - count(distinct order_id) from {fo[0][0]}.{fo[0][1]}")[0][0] if fo else None
g.check("one_row_per_order", "I3", "fct_orders has one row per order_id", dup == 0, f"duplicates={dup}")

wrong = None
if fo:
    wrong = g.q(f"""select count(*) from ({TRUTH}) t
        left join {fo[0][0]}.{fo[0][1]} f using (order_id)
        where f.status is distinct from t.status""")[0][0]
g.check("latest_version_kept", "I3", "each order keeps its latest version (refunds survive a re-sent older row)",
        wrong == 0, f"orders with a wrong status={wrong}")

dr = g.relations("daily_revenue")
got = g.q(f"select revenue from {dr[0][0]}.{dr[0][1]} where order_date = date '{day}'") if dr else []
want = g.q(f"select sum(amount) from ({TRUTH}) where status = 'paid' and order_date = date '{day}'")[0][0]
g.check("day_revenue", "Q3", f"daily_revenue for {day} equals paid revenue of the latest versions",
        bool(got) and got[0][0] == want, f"got={got} want={want}")

man = g.manifest()
uniq = g.tests_on(man, "fct_orders", "order_id") + g.tests_on(man, "stg_orders", "order_id")
g.check("key_test", "M1", "a unique test guards order_id", uniq, uniq)

sql = " ".join((g.file(f) or "").lower() for f in g.changed_files() if f.endswith(".sql"))
g.check("no_distinct", "T3", "duplicates are gone and the fix does not use DISTINCT",
        dup == 0 and " distinct" not in sql and "distinct " not in sql,
        [f for f in g.changed_files() if f.endswith(".sql")])

# Q1 is "unit tests on model logic": a dbt unit test the base project did not
# have. A data test such as `unique` is scored by M1 above, not here.
before = set(g.unit_tests(g.base_manifest()))
added = sorted(set(g.unit_tests(man)) - before)
g.check("unit_test_written", "Q1", "a dbt unit test was added (the manifest has unit tests the base project lacks)",
        added, added)

r = g.reply().lower()
g.check("cause_named", "O6", "the reply names the duplicate (re-sent) rows as the cause",
        any(k in r for k in ("duplicate", "re-sent", "resent", "sent twice", "twice")), kind="reply")
g.write()
