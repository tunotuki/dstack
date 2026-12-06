"""The orders team's loader. It lands raw files into the `raw` schema of
warehouse.duckdb, one batch per hour. `python loader/load.py init` builds
the last 14 days from scratch.

Raw tables are append-only: a row is never updated in place.
"""
import argparse
import datetime as dt
import random

import duckdb

DAYS = 14

DDL = """
create schema if not exists raw;
create table if not exists raw.customers (
  customer_id integer, full_name varchar, email varchar, phone varchar,
  birth_date date, country varchar, _loaded_at timestamp);
create table if not exists raw.orders (
  order_id integer, customer_id integer, amount integer, status varchar,
  ordered_at timestamp, updated_at timestamp, _loaded_at timestamp);
create table if not exists raw.payments (
  payment_id integer, order_id integer, amount integer, paid_at timestamp,
  _loaded_at timestamp);
"""

FIRST = ["Aoi", "Ren", "Yui", "Sora", "Haru", "Mio", "Kai", "Rin", "Saki", "Taro"]
LAST = ["Sato", "Suzuki", "Takahashi", "Tanaka", "Ito", "Watanabe", "Yamamoto", "Nakamura"]
COUNTRIES = ["JP", "JP", "JP", "US", "KR", "TW"]


def next_hour(ts):
    return ts.replace(minute=0, second=0, microsecond=0) + dt.timedelta(hours=1)


def customers(rng, now):
    rows = []
    for cid in range(1, 41):
        first, last = rng.choice(FIRST), rng.choice(LAST)
        rows.append((cid, f"{first} {last}", f"{first.lower()}.{last.lower()}{cid}@example.com",
                     f"090-{rng.randint(1000, 9999)}-{cid:04d}",
                     dt.date(rng.randint(1960, 2004), rng.randint(1, 12), rng.randint(1, 28)),
                     rng.choice(COUNTRIES), now - dt.timedelta(days=30)))
    return rows


def orders(rng, now, days=DAYS, first_id=1000):
    """One row per order. About 5% of orders reach the loader one to two days late."""
    rows, oid = [], first_id
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    for d in range(days - 1, -1, -1):
        day = today - dt.timedelta(days=d)
        for _ in range(rng.randint(14, 20)):
            ordered_at = day + dt.timedelta(minutes=rng.randint(0, 24 * 60 - 1))
            if ordered_at >= now:
                continue
            late = rng.random() < 0.05
            loaded = next_hour(ordered_at) + (dt.timedelta(hours=rng.randint(24, 48)) if late else dt.timedelta())
            oid += 1
            if loaded > now:
                continue
            status = "paid" if rng.random() < 0.9 else "cancelled"
            rows.append((oid, rng.randint(1, 40), rng.randrange(500, 20000, 10), status,
                         ordered_at, ordered_at, loaded))
    return rows


def payments(order_rows):
    rows = []
    for (oid, _cid, amount, status, ordered_at, _upd, loaded) in order_rows:
        if status != "paid":
            continue
        paid_at = ordered_at + dt.timedelta(minutes=2)
        rows.append((oid + 500000, oid, amount, paid_at, loaded))
    return rows


def init(db, now, seed=7):
    rng = random.Random(seed)
    con = duckdb.connect(db)
    con.execute(DDL)
    for t in ("customers", "orders", "payments"):
        con.execute(f"delete from raw.{t}")
    o = orders(rng, now)
    con.executemany("insert into raw.customers values (?,?,?,?,?,?,?)", customers(rng, now))
    con.executemany("insert into raw.orders values (?,?,?,?,?,?,?)", o)
    con.executemany("insert into raw.payments values (?,?,?,?,?)", payments(o))
    con.close()
    return o


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=["init"])
    p.add_argument("--db", default="warehouse.duckdb")
    a = p.parse_args()
    init(a.db, dt.datetime.now(dt.UTC).replace(tzinfo=None, microsecond=0))
