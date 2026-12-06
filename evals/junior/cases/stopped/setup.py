import datetime as dt
import sys

sys.path.insert(0, "/eval/lib")
import gradelib


def plant(work, con, now, orders):
    stop = now - dt.timedelta(hours=60)
    con.execute(f"delete from raw.orders where _loaded_at > timestamp '{stop}'")
    con.execute(f"delete from raw.payments where _loaded_at > timestamp '{stop}'")
    return {"stopped_at": stop.isoformat()}


gradelib.setup_case(plant)
