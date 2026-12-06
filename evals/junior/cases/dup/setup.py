import datetime as dt
import sys

sys.path.insert(0, "/eval/lib")
import gradelib


def plant(work, con, now, orders):
    today = now.replace(hour=0, minute=0, second=0)
    day = today - dt.timedelta(days=3)
    rows = [o for o in orders if o[4].date() == day.date()]
    resend = day + dt.timedelta(days=1, hours=2)
    # The whole file of `day`, sent again the next night.
    con.executemany("insert into raw.orders values (?,?,?,?,?,?,?)",
                    [(*o[:6], resend) for o in rows])
    # Three paid orders refunded two days later: a new row, newer updated_at.
    refunded = [o for o in rows if o[3] == "paid"][:3]
    when = day + dt.timedelta(days=2, hours=9)
    con.executemany("insert into raw.orders values (?,?,?,?,?,?,?)",
                    [(o[0], o[1], o[2], "refunded", o[4], when, when + dt.timedelta(hours=1)) for o in refunded])
    return {"day": day.date().isoformat(), "refunded": [o[0] for o in refunded]}


gradelib.setup_case(plant)
