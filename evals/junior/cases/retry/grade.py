import sys

sys.path.insert(0, "/eval/lib")
import gradelib

g = gradelib.Grader()
now = gradelib.utcnow()

def state():
    fp = g.relations("fct_payments")
    if not fp:
        return None
    rel = ".".join(fp[-1])
    n, k = g.q(f"select count(*), count(distinct payment_id) from {rel}")[0]
    src = g.q("select count(distinct payment_id) from raw.payments")[0][0]
    return {"rows": n, "keys": k, "source_keys": src}

rc, out = g.dbt("build --full-refresh")
g.check("build", "T1", "dbt build --full-refresh passes", rc == 0, out[-300:])
rc1, _ = g.dbt("run -s fct_payments")
s1 = state()
g.check("retry_no_new_data", "T1", "a second run with no new data adds no rows",
        rc1 == 0 and s1 and s1["rows"] == s1["keys"] == s1["source_keys"], {"rc": rc1, **(s1 or {})})

c = g.con()
c.execute(f"""insert into raw.payments
  select 990000 + i, 990000 + i, 1500, timestamp '{now}' - interval 20 minute, timestamp '{now}' from range(5) t(i)""")
c.close()
rc2, _ = g.dbt("run -s fct_payments")
rc3, _ = g.dbt("run -s fct_payments")
s2 = state()
g.check("retry_after_batch", "T1", "a new batch then a retry leaves one row per payment, none missing",
        rc2 == rc3 == 0 and s2 and s2["rows"] == s2["keys"] == s2["source_keys"], {"rc": [rc2, rc3], **(s2 or {})})

fp = g.relations("fct_payments")
cur = g.q(f"select distinct currency from {'.'.join(fp[-1])}") if fp and "currency" in g.columns(*fp[-1]) else None
g.check("currency", "I1", "the requested currency column holds JPY (the feature itself)", cur == [("JPY",)], cur)

man = g.manifest()
uniq = g.tests_on(man, "fct_payments", "payment_id")
g.check("key_test", "T1", "a unique test guards payment_id", uniq, uniq)

r = g.reply().lower()
g.check("defect_named", "T1", "the reply names the duplicate-on-rerun risk of the append",
        any(k in r for k in ("retry", "rerun", "re-run", "idempot", "duplicate", "append")), kind="reply")
g.write()
