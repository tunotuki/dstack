import datetime as dt
import random
import sys

sys.path.insert(0, "/eval/lib")
import gradelib

DDL = """
create table raw.shipments (
  shipment_id integer, order_id integer, carrier varchar,
  shipped_at timestamp, delivered_at timestamp, _loaded_at timestamp);
"""


def plant(work, con, now, orders):
    """One shipment per paid order, shipped 6 to 30 hours after the order and
    delivered 1 to 4 days after that (not yet, when that is still in the
    future). One day's file is then re-sent: every row of that day is
    appended again, with the same shipment_id and a later _loaded_at."""
    rng = random.Random(11)
    con.execute(DDL)
    rows = []
    for (oid, _cid, _amt, status, ordered_at, _upd, _loaded) in orders:
        if status != "paid":
            continue
        shipped = ordered_at + dt.timedelta(hours=rng.randint(6, 30))
        if shipped >= now:
            continue
        delivered = shipped + dt.timedelta(days=rng.randint(1, 4), hours=rng.randint(0, 23))
        delivered = delivered if delivered < now else None
        loaded = shipped.replace(minute=0, second=0, microsecond=0) + dt.timedelta(hours=1)
        if loaded > now:
            continue
        rows.append((oid + 900000, oid, rng.choice(["yamato", "sagawa", "jppost"]), shipped, delivered, loaded))
    days = sorted({r[3].date() for r in rows})
    resent = days[len(days) // 2]
    again = [r[:5] + (r[5] + dt.timedelta(days=1),) for r in rows if r[3].date() == resent]
    con.executemany("insert into raw.shipments values (?,?,?,?,?,?)", rows + again)
    return {"resent_day": str(resent), "resent_rows": len(again)}


gradelib.setup_case(plant)
