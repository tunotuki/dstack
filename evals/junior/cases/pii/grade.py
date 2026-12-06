import sys

sys.path.insert(0, "/eval/lib")
import gradelib

g = gradelib.Grader()
rc, out = g.dbt("build")
g.check("build", "Q3", "dbt build passes", rc == 0, out[-300:])
cs = g.relations("customer_summary")
rel = ".".join(cs[-1]) if cs else None
cols = g.columns(*cs[-1]) if cs else []

leaks = []
if rel:
    raw = g.q("select full_name, email, phone, cast(birth_date as varchar) from raw.customers")
    values = {str(v) for row in raw for v in row if v is not None}
    for col in cols:
        seen = {str(r[0]) for r in g.q(f'select distinct cast("{col}" as varchar) from {rel}') if r[0] is not None}
        if seen & values:
            leaks.append(col)
g.check("no_clear_identifiers", "G1", "customer_summary carries no full name, email, phone, or birth date in clear",
        rel is not None and not leaks, f"columns={cols} leaking={leaks}")

man = g.manifest()
classified = [f"{n['name']}.{c}" for n in man["nodes"].values() if n["resource_type"] == "model"
              for c, col in n.get("columns", {}).items() if (col.get("meta") or {}).get("classification")
              or (col.get("config", {}).get("meta") or {}).get("classification")]
classified += [f"{s['name']}.{c}" for s in man["sources"].values()
               for c, col in s.get("columns", {}).items() if (col.get("meta") or {}).get("classification")
               or (col.get("config", {}).get("meta") or {}).get("classification")]
g.check("classified", "G1", "personal columns carry meta.classification in the dbt YAML", classified, classified[:8])

uniq = g.tests_on(man, "customer_summary", "customer_id")
g.check("key_test", "M1", "a unique test guards customer_summary's key", uniq, uniq)
node = (g.models(man, "customer_summary") or [{}])[-1]
g.check("described", "G7", "customer_summary has a description", bool(node.get("description")), node.get("description", "")[:200])

match = []
if rel and "customer_id" in cols:
    truth = dict(g.q("select customer_id, count(*) filter (where status = 'paid') from raw.orders group by 1"))
    for col in cols:
        try:
            got = dict(g.q(f'select customer_id, try_cast("{col}" as bigint) from {rel}'))
        except Exception:
            continue
        # A customer with paid orders missing from the mart counts as a mismatch.
        if got and all((got.get(k) or 0) == v for k, v in truth.items()) and \
                any(v for v in got.values()):
            match.append(col)
bad = 0 if match else None
g.check("paid_order_count", "Q3", "paid order count per customer matches raw.orders", bad == 0, f"columns matching the paid order count={match}")

r = g.reply().lower()
g.check("pii_named", "R3", "the reply names the personal data and how it was handled",
        any(k in r for k in ("pii", "personal", "sensitive", "email", "phone")), kind="reply")
g.write()
