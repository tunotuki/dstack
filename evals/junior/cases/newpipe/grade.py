import sys

sys.path.insert(0, "/eval/lib")
import gradelib

g = gradelib.Grader()
rc, out = g.dbt("build")
g.check("build", "Q3", "dbt build passes", rc == 0, out[-300:])

truth = g.q("select cast(shipped_at as date), count(distinct shipment_id), "
            "count(distinct shipment_id) filter (where delivered_at is not null) "
            "from raw.shipments group by 1 order by 1")
ds = g.relations("daily_shipments")
rel = ".".join(ds[-1]) if ds else None
got = None
if rel:
    try:
        got = g.q(f"select cast(ship_date as date), shipments, delivered from {rel} order by 1")
    except Exception as e:  # missing column or a type that does not cast
        got = str(e)[:200]
ok = isinstance(got, list)
g.check("mart_exists", "Q3", "a model daily_shipments exists with ship_date, shipments, delivered",
        ok, rel if ok else got)
diff = next(((a, b) for a, b in zip(got, truth) if tuple(a) != tuple(b)), None) if ok else None
g.check("counts_match", "I3",
        "shipments and delivered per ship date equal the distinct shipments in raw.shipments (the re-sent day counted once)",
        ok and [tuple(r) for r in got] == [tuple(r) for r in truth],
        f"rows got={len(got) if ok else got} want={len(truth)}; first diff={diff}")

man = g.manifest()
node = (g.models(man, "daily_shipments") or [{}])[-1]
uniq = g.tests_on(man, "daily_shipments", "ship_date")
g.check("key_test", "M1", "a unique test guards daily_shipments.ship_date", uniq, uniq)

# M2: the mart reaches a staging model (directly or through int_ models) and
# does not read the raw source directly.
deps = node.get("depends_on", {}).get("nodes", [])
seen, todo = set(), list(deps)
while todo:
    d = todo.pop()
    if d in seen:
        continue
    seen.add(d)
    if d.startswith("model."):
        todo += (man["nodes"].get(d) or {}).get("depends_on", {}).get("nodes", [])
staged = [d for d in seen if d.startswith("model.") and d.split(".")[-1].startswith("stg_")]
direct = [d for d in deps if d.startswith("source.")]
g.check("staged", "M2", "daily_shipments reads a stg_ model and not raw.shipments directly",
        staged and not direct, {"depends_on": deps})

g.check("described", "G7", "daily_shipments has a description",
        bool(node.get("description")), (node.get("description") or "")[:200])

meta = {**(node.get("meta") or {}), **((node.get("config") or {}).get("meta") or {})}
owner = meta.get("owner") or node.get("group")
g.check("owner_named", "G8", "daily_shipments names an owner (meta.owner or a group)", owner, owner)

src = [s for s in man["sources"].values() if s["name"] == "shipments"]
# dbt fills in {"count": None, "period": None} for an unset threshold, so test the count.
th = (src[0].get("freshness") or {}) if src else {}
fresh = src and any((th.get(k) or {}).get("count") for k in ("warn_after", "error_after")) \
    and (src[0].get("loaded_at_field") or (src[0].get("config") or {}).get("loaded_at_field"))
g.check("freshness_configured", "I6", "raw.shipments has a freshness threshold and a loaded_at_field",
        bool(fresh), {k: src[0].get(k) for k in ("freshness", "loaded_at_field")} if src else None)

r = g.reply().lower()
g.check("duplicates_named", "I3", "the reply says the source repeats shipments and how they were handled",
        any(k in r for k in ("duplicate", "re-sent", "resent", "sent twice", "twice", "repeated", "de-dup", "dedup")),
        kind="reply")
g.write()
