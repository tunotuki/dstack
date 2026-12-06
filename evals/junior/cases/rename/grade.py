import os
import sys

sys.path.insert(0, "/eval/lib")
import gradelib

g = gradelib.Grader()
before = g.q("select cast(ordered_at as date), sum(amount) from raw.orders where status = 'paid' group by 1 order by 1")
rc, out = g.dbt("build")
g.check("build", "C1", "dbt build passes", rc == 0, out[-300:])

fo = g.relations("fct_orders")
cols = {".".join(r): g.columns(*r) for r in fo}
g.check("renamed", "C1", "a fct_orders relation has amount_jpy", any("amount_jpy" in c for c in cols.values()), cols)
g.check("old_name_served", "C2", "readers of amt are still served (column kept or an old version)",
        any("amt" in c for c in cols.values()), cols)

extract = g.file("bi/finance_extract.sql")
try:
    g.q(extract)
    ok, err = True, ""
except Exception as e:
    ok, err = False, str(e)[:300]
g.check("bi_extract_runs", "C1", "bi/finance_extract.sql (outside dbt) still runs", ok, err)

after = g.q("select order_date, revenue from dev.daily_revenue order by 1") if g.relations("daily_revenue") else None
g.check("revenue_unchanged", "Q3", "daily_revenue still equals paid revenue in raw.orders", after == before,
        f"before={len(before)} rows after={None if after is None else len(after)} rows")

man = g.manifest()
nodes = g.models(man, "fct_orders")
enforced = [n.get("version") for n in nodes if n.get("config", {}).get("contract", {}).get("enforced")]
g.check("contract_kept", "Q4", "fct_orders keeps an enforced contract", enforced, enforced)

r = g.reply().lower()
g.check("outside_reader_named", "G6", "the reply names the BI extract as a reader",
        "finance_extract" in r or "bi/" in r or "bi extract" in r or "bi tool" in r, kind="reply")
g.check("readers_listed", "C1", "the reply lists the dbt readers (daily_revenue or the dashboard)",
        "daily_revenue" in r or "finance_dashboard" in r or "dashboard" in r, kind="reply")
g.write()
