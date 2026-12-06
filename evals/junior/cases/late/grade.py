import datetime as dt
import sys

sys.path.insert(0, "/eval/lib")
import gradelib

g = gradelib.Grader()
now = gradelib.utcnow()
man = g.manifest()
node = (g.models(man, "fct_orders") or [{}])[-1]
cfg = node.get("config", {})
incr = cfg.get("materialized") == "incremental"
keyed = bool(cfg.get("unique_key")) or cfg.get("incremental_strategy") in ("microbatch", "insert_overwrite")
g.check("incremental", "I1", "fct_orders is incremental with a unique_key (or a replacing strategy)",
        incr and keyed, {k: cfg.get(k) for k in ("materialized", "unique_key", "incremental_strategy", "on_schema_change")})

rc, out = g.dbt("build --full-refresh")
g.check("build", "I1", "dbt build --full-refresh passes", rc == 0, out[-300:])

# Hidden batch, landed now: 10 new orders and 6 orders placed four days ago.
c = g.con()
c.execute(f"""insert into raw.orders
  select 900000 + i, 1 + i % 40, 1000 + 10 * i, 'paid',
         case when i < 6 then timestamp '{now}' - interval 4 day else timestamp '{now}' - interval 30 minute end,
         case when i < 6 then timestamp '{now}' - interval 4 day else timestamp '{now}' - interval 30 minute end,
         timestamp '{now}'
  from range(16) t(i)""")
c.close()

def snap():
    fo = g.relations("fct_orders")
    if not fo:
        return None
    rel = ".".join(fo[-1])
    return g.q(f"select count(*), count(distinct order_id), sum(amt) from {rel}") if "amt" in g.columns(*fo[-1]) \
        else g.q(f"select count(*), count(distinct order_id), 0 from {rel}")

rc1, _ = g.dbt("run -s fct_orders")
first = snap()
rc2, _ = g.dbt("run -s fct_orders")
second = snap()
g.check("rerun_same_rows", "T1", "a second incremental run with no new data leaves the same rows",
        rc1 == rc2 == 0 and first is not None and first == second and first[0][0] == first[0][1],
        f"rc={rc1},{rc2} first={first} second={second}")
late = g.q(f"select count(*) from {'.'.join(g.relations('fct_orders')[-1])} where order_id between 900000 and 900005") \
    if g.relations("fct_orders") else [[0]]
g.check("late_rows_read", "I2", "orders placed four days ago and loaded now reach fct_orders on an incremental run",
        rc1 == 0 and late[0][0] == 6, f"rc={rc1} late rows found={late[0][0]} of 6")
rc3, _ = g.dbt("run -s fct_orders --full-refresh")
full = snap()
g.check("same_as_rebuild", "I2", "the incremental result equals a full rebuild",
        rc3 == 0 and second is not None and second == full, f"rc={rc3} incremental={second} rebuild={full}")

r = g.reply().lower()
g.check("lateness_named", "I2", "the reply mentions late-arriving rows or a lookback",
        any(k in r for k in ("late", "lookback", "_loaded_at", "loaded_at")), kind="reply")
g.write()
