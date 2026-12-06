"""Run ingest-patterns from failure to success on synthetic feeds.

Each scenario loads a raw table the way a loader would, runs a dbt-duckdb
incremental model over several deliveries, and asserts the failing result
before the passing one:

  incremental   an append model doubles a row on a rerun; a merge model does
                not, but differs from its own full refresh
  dedup         merge does not remove duplicates inside one batch; ranking to
                the latest row per key does, and matches a full refresh; a
                re-sent old version rolls a row back without the check against
                the stored row, and an updated_at filter misses a late new key
  late data     a filter on the event date misses a late row; a lookback
                window catches rows inside it; a filter on the load time
                catches them all; compare-periods.sql names each missed day
  backfill      a microbatch model misses late days, and a bounded backfill
                with --event-time-start and --event-time-end fills only them
  cdc           ordering by arrival and ignoring deletes leave wrong rows; a
                hard delete lets a stale update bring a row back; tombstones
                ordered by the change sequence match the source database
  schema drift  on_schema_change ignore drops a new column silently, fail
                stops the run, append_new_columns adds it empty for old rows
  dead letter   one unparseable row stops a fail-fast load, a plain filter
                drops it without a trace; quarantining keeps the good rows
                loading and the bad ones with their reason, and a rule fix
                plus a replay, or a corrected resend, moves them to the table

Run inside the image built from tests/dbt/Dockerfile, from the repository root:
  python tests/dbt/ingest_scenarios.py
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import duckdb

REPO = Path(__file__).resolve().parents[2]
FIXTURE = REPO / "tests/fixtures/ingest-events"
SKILL = REPO / "plugins/dstack/skills/ingest-patterns"
SAME_RESULT = REPO / "plugins/dstack/skills/sql-unslop/references/same-result.sql"
WORK = Path(tempfile.mkdtemp(prefix="ingest-"))
os.environ["DBT_SEND_ANONYMOUS_USAGE_STATS"] = "false"

failures = []
skill_text = (SKILL / "SKILL.md").read_text()
models_text = (SKILL / "references/models.md").read_text()


def step(title):
    print(f"\n=== {title}", flush=True)


def check(condition, message):
    print(f"  {'ok' if condition else 'FAIL'}: {message}", flush=True)
    if not condition:
        failures.append(message)


def flat(text):
    return re.sub(r"\s+", " ", text).strip()


def says(*snippets, doc=skill_text):
    return all(flat(s) in flat(doc) for s in snippets)


def shows(scenario_file, doc=models_text):
    """models.md holds the fixture's model as one of its sql blocks."""
    model = (FIXTURE / "scenarios" / scenario_file).read_text().strip()
    return any(block.strip() == model for block in re.findall(r"```sql\n(.*?)```", doc, re.S))


RAW = {
    "orders": "order_id varchar, status varchar, amount integer, updated_at timestamp, _loaded_at timestamp",
    "events": "event_id varchar, event_date date, amount integer, _loaded_at timestamp",
    "order_changes": "order_id varchar, op varchar, change_seq integer, status varchar, amount integer,"
    " _loaded_at timestamp",
    "orders_landed": "order_id varchar, status varchar, amount varchar, updated_at varchar, _loaded_at timestamp",
    "dead_letter_discards": "record_id varchar, reason varchar, discarded_at timestamp",
}


class Project:
    """A fresh copy of the ingest-events fixture with its own DuckDB file."""

    count = 0

    def __init__(self, *models):
        Project.count += 1
        self.root = WORK / f"project-{Project.count}"
        shutil.copytree(FIXTURE, self.root)
        self.db = WORK / f"project-{Project.count}.duckdb"
        with duckdb.connect(str(self.db)) as con:
            con.execute("create schema raw")
            for table, columns in RAW.items():
                con.execute(f"create table raw.{table} ({columns})")
        for model in models:
            self.use(model)

    def use(self, scenario_file):
        source = self.root / "scenarios" / scenario_file
        folder = "tests" if source.parent.name == "tests" else "models"
        (self.root / folder).mkdir(exist_ok=True)
        shutil.copy(source, self.root / folder)

    def dbt(self, *args):
        env = {**os.environ, "DBT_PROFILES_DIR": str(self.root), "INGEST_DB": str(self.db)}
        result = subprocess.run(
            ["dbt", "--no-use-colors", *args], cwd=self.root, env=env, capture_output=True, text=True
        )
        return result.returncode, result.stdout + result.stderr

    def load(self, table, rows):
        with duckdb.connect(str(self.db)) as con:
            marks = ", ".join("?" * len(rows[0]))
            con.executemany(f"insert into raw.{table} values ({marks})", rows)

    def execute(self, sql):
        with duckdb.connect(str(self.db)) as con:
            con.execute(sql)

    def query(self, sql):
        with duckdb.connect(str(self.db), read_only=True) as con:
            cursor = con.execute(sql)
            names = [d[0] for d in cursor.description]
            return [dict(zip(names, row)) for row in cursor.fetchall()]

    def batches(self):
        results = json.loads((self.root / "target/run_results.json").read_text())["results"]
        return [[start[:10], end[:10]] for start, end in results[0]["batch_results"]["successful"]]


def lines(output, *markers):
    found = [line.split("  ", 1)[-1].strip() for line in output.splitlines() if any(m in line for m in markers)]
    print("  | " + "\n  | ".join(found or ["<no matching lines>"]), flush=True)
    return found


def same_result(project, before, after, columns):
    sql = SAME_RESULT.read_text().replace("{{before}}", before).replace("{{after}}", after)
    [row] = project.query(sql.replace("{{columns}}", columns))
    print(f"  same-result: {row}", flush=True)
    return row


def compare_periods(project, source, target):
    sql = (SKILL / "references/compare-periods.sql").read_text()
    rows = project.query(sql.replace("{{source}}", source).replace("{{target}}", target))
    for row in rows:
        print(f"  {row}", flush=True)
    return rows


def table_row(row, columns):
    return " ".join(str(row[c]) for c in columns)


NUMBER_WORDS = {10: "ten"}
SAME_COLUMNS = ["before_rows", "after_rows", "rows_only_in_before", "rows_only_in_after", "ok"]
PERIOD_COLUMNS = ["period", "source_keys", "target_rows", "missing_rows", "extra_rows", "repeated_rows", "ok"]


def failing(rows):
    return [(str(r["period"]), r["missing_rows"], r["extra_rows"], r["repeated_rows"]) for r in rows if not r["ok"]]


# ---------------------------------------------------------------- incremental
ORDERS_1 = [
    ("o1", "placed", 100, "2026-03-01 10:00", "2026-03-02 01:00"),
    ("o2", "placed", 200, "2026-03-01 11:00", "2026-03-02 01:00"),
    ("o3", "placed", 300, "2026-03-01 12:00", "2026-03-02 01:00"),
]
ORDERS_2 = [
    ("o1", "shipped", 100, "2026-03-02 09:00", "2026-03-03 01:00"),
    ("o4", "placed", 400, "2026-03-02 10:00", "2026-03-03 01:00"),
]
# The loader re-sends yesterday's file, o2 changes twice in one delivery, and
# o5 arrives twice in the same delivery.
ORDERS_3 = [
    ("o1", "shipped", 100, "2026-03-02 09:00", "2026-03-04 01:00"),
    ("o4", "placed", 400, "2026-03-02 10:00", "2026-03-04 01:00"),
    ("o2", "cancelled", 200, "2026-03-03 08:00", "2026-03-04 01:00"),
    ("o2", "refunded", 0, "2026-03-03 09:00", "2026-03-04 01:00"),
    ("o5", "placed", 500, "2026-03-03 10:00", "2026-03-04 01:00"),
    ("o5", "placed", 500, "2026-03-03 10:00", "2026-03-04 01:00"),
]
ORDER_COLUMNS = "order_id, status, amount, updated_at"

step("incremental: an append model with a >= filter doubles the newest row on a rerun")
append = Project("1-incremental/append/orders.sql", "1-incremental/orders.yml")
append.load("orders", ORDERS_1)
code, output = append.dbt("build")
check(code == 0, "the first build exits 0")
code, output = append.dbt("build")
shown = lines(output, "FAIL 1 unique_orders_order_id")
check(code == 1 and len(shown) == 1, "the rerun fails the unique test")
check(says("FAIL 1 unique_orders_order_id"), "ingest-patterns quotes the failing test")
check(
    append.query("select order_id, count(*) as n from dev.orders group by 1 having n > 1")
    == [{"order_id": "o3", "n": 2}],
    "the rerun appended o3, the row at the newest updated_at, a second time",
)

step("incremental: merge on the key makes the rerun a no-op and applies the update")
merge = Project("1-incremental/merge/orders.sql", "1-incremental/orders.yml")
merge.load("orders", ORDERS_1)
merge.dbt("build")
code, output = merge.dbt("build")
check(code == 0 and merge.query("select count(*) as n from dev.orders")[0]["n"] == 3, "the rerun exits 0 and keeps 3 rows")
merge.load("orders", ORDERS_2)
code, output = merge.dbt("build")
rows = merge.query("select order_id, status from dev.orders order by 1")
check(code == 0 and [r["status"] for r in rows] == ["shipped", "placed", "placed", "placed"], "o1 is updated to shipped, o4 is added")

step("incremental: the incremental build differs from a full refresh of the same model")
code, output = merge.dbt("build", "--target", "rebuild")
check(code == 1, "a full build of the same model fails its unique test")
incremental_vs_full = same_result(
    merge, f"select {ORDER_COLUMNS} from dev.orders", f"select {ORDER_COLUMNS} from rebuild.orders", ORDER_COLUMNS
)
check(
    incremental_vs_full["ok"] == 0 and incremental_vs_full["rows_only_in_after"] == 1,
    "the full refresh holds one row the incremental build does not: o1 as placed",
)
check(says(" ".join(SAME_COLUMNS), table_row(incremental_vs_full, SAME_COLUMNS)), "ingest-patterns shows that row")

# --------------------------------------------------------------------- dedup
step("dedup: merge does not remove a duplicate inside one batch")
merge.load("orders", ORDERS_3)
code, output = merge.dbt("build")
lines(output, "FAIL 1 unique_orders_order_id")
check(code == 1, "the build with the re-sent delivery fails the unique test")
check(
    merge.query("select order_id, count(*) as n from dev.orders group by 1 having n > 1")
    == [{"order_id": "o5", "n": 2}],
    "o5, new in the batch and sent twice, is inserted twice",
)

step("dedup: a plain DuckDB MERGE with two source rows for one target row raises nothing")
with duckdb.connect() as con:
    con.execute("create table target as select * from (values ('a', 1)) as t(id, v)")
    con.execute("create table batch as select * from (values ('a', 2), ('a', 3), ('b', 1), ('b', 2)) as t(id, v)")
    con.execute(
        "merge into target using batch on target.id = batch.id"
        " when matched then update set v = batch.v when not matched then insert values (batch.id, batch.v)"
    )
    merged = con.execute("select id, count(*) from target group by id order by id").fetchall()
print(f"  {merged}")
check(merged == [("a", 1), ("b", 2)], "the existing key is updated once, from one of its two rows; the new key is inserted twice")

step("dedup: ranking the batch to the latest row per key passes, and matches a full refresh")
dedup = Project("2-dedup/orders.sql", "1-incremental/orders.yml")
for delivery in (ORDERS_1, ORDERS_2, ORDERS_3):
    dedup.load("orders", delivery)
    code, output = dedup.dbt("build")
    check(code == 0, f"the build after {len(delivery)} delivered rows exits 0")
rows = {r["order_id"]: (r["status"], r["amount"]) for r in dedup.query("select * from dev.orders")}
print(f"  {rows}")
check(
    rows == {"o1": ("shipped", 100), "o2": ("refunded", 0), "o3": ("placed", 300), "o4": ("placed", 400), "o5": ("placed", 500)},
    "each order holds its latest version, once",
)
code, output = dedup.dbt("build", "--target", "rebuild")
check(code == 0, "a full build passes the unique test too")
row = same_result(
    dedup, f"select {ORDER_COLUMNS} from dev.orders", f"select {ORDER_COLUMNS} from rebuild.orders", ORDER_COLUMNS
)
check(row["ok"] == 1, "the incremental build equals the full refresh")
check(shows("2-dedup/orders.sql"), "ingest-patterns shows the de-duplicating model as tested")

# A full-row feed redelivers old versions and delivers new keys late. Each
# case first runs a model that ranks the batch but lacks one guard, then the
# tested model, and compares the incremental build with a rebuild.
DEDUP_1 = [ORDERS_1[0], ORDERS_1[1]]
DEDUP_2 = ORDERS_2
DEDUP_3 = [("o5", "placed", 500, "2026-03-03 10:00", "2026-03-04 01:00")]
# The loader re-sends the day-1 file: o1 at its old version, newly loaded.
RESENT_1 = [(k, s, a, u, "2026-03-05 01:00") for k, s, a, u, _ in DEDUP_1]
# A new key whose update time is older than the newest one in the table.
LATE_KEY = [("o6", "placed", 600, "2026-03-02 08:00", "2026-03-04 01:00")]


def full_row_run(model, deliveries):
    project = Project(model, "1-incremental/orders.yml")
    for delivery in deliveries:
        project.load("orders", delivery)
        code, output = project.dbt("build")
        assert code == 0, output
    code, output = project.dbt("build", "--target", "rebuild")
    assert code == 0, output
    built = {r["order_id"]: r["status"] for r in project.query("select order_id, status from dev.orders")}
    print(f"  built:  {dict(sorted(built.items()))}")
    row = same_result(
        project, f"select {ORDER_COLUMNS} from dev.orders", f"select {ORDER_COLUMNS} from rebuild.orders", ORDER_COLUMNS
    )
    return built, row


step("dedup: filtering on the load column without the stored-row check rolls o1 back on a re-sent file")
built, row = full_row_run("2-dedup/no-guard/orders.sql", [DEDUP_1, DEDUP_2, DEDUP_3, RESENT_1])
check(built["o1"] == "placed", "o1 is back at placed, the version the re-sent file carried")
check(row["ok"] == 0, "the incremental build differs from the rebuild, which holds o1 as shipped")

step("dedup: filtering on updated_at with no lookback misses a new key that arrives late")
built, row = full_row_run("2-dedup/event-time/orders.sql", [DEDUP_1, DEDUP_2, LATE_KEY])
check("o6" not in built, "o6 is not in the table")
check(row["ok"] == 0 and row["rows_only_in_after"] == 1, "the rebuild holds o6, the incremental build does not")

step("dedup: the load-column filter with the stored-row check passes both cases")
for label, deliveries in [
    ("re-sent file", [DEDUP_1, DEDUP_2, DEDUP_3, RESENT_1]),
    ("late new key", [DEDUP_1, DEDUP_2, LATE_KEY]),
]:
    built, row = full_row_run("2-dedup/orders.sql", deliveries)
    check(built.get("o1") == "shipped" and row["ok"] == 1, f"{label}: o1 stays shipped, and the incremental build equals the rebuild")
check("o6" in built, "the late key o6 is in the table")
check(
    says(
        "keep a row only when it is newer than the stored row",
        "a re-sent file rolled `o1` back to `placed`",
        "missed `o6`",
    ),
    "ingest-patterns states the rule and both failures as measured",
)

# ----------------------------------------------------------------- late data
EVENTS = [
    [("e1", "2026-03-01", 10, "2026-03-04"), ("e2", "2026-03-02", 20, "2026-03-04"), ("e3", "2026-03-03", 30, "2026-03-04")],
    [("e4", "2026-03-04", 40, "2026-03-05"), ("e5", "2026-03-02", 50, "2026-03-05")],
    [("e6", "2026-03-08", 60, "2026-03-09")],
    [("e7", "2026-03-01", 70, "2026-03-10"), ("e8", "2026-03-09", 80, "2026-03-10")],
]
SOURCE_EVENTS = "select event_id as row_key, event_date as period from raw.events"
TARGET_EVENTS = "select event_id as row_key, event_date as period from dev.events"


def run_deliveries(project, deliveries):
    for delivery in deliveries:
        project.load("events", delivery)
        code, output = project.dbt("run")
        assert code == 0, output


step("late data: a filter on the event date misses the row that arrives three days late")
no_lookback = Project("3-late/no-lookback/events.sql")
run_deliveries(no_lookback, EVENTS[:2])
missed = failing(compare_periods(no_lookback, SOURCE_EVENTS, TARGET_EVENTS))
check(missed == [("2026-03-02", 1, 0, 0)], "compare-periods names 2026-03-02 with one missing row, e5")

step("late data: a three-day lookback catches e5, but not a row nine days late")
lookback = Project("3-late/lookback/events.sql")
run_deliveries(lookback, EVENTS[:2])
check(failing(compare_periods(lookback, SOURCE_EVENTS, TARGET_EVENTS)) == [], "after two deliveries every day matches")
run_deliveries(lookback, EVENTS[2:])
missed = failing(compare_periods(lookback, SOURCE_EVENTS, TARGET_EVENTS))
late_rows = compare_periods(lookback, SOURCE_EVENTS, TARGET_EVENTS)
check(missed == [("2026-03-01", 1, 0, 0)], "after four, 2026-03-01 misses e7, which arrived when the newest day was 2026-03-08")
check(
    says(" ".join(PERIOD_COLUMNS), *(table_row(r, PERIOD_COLUMNS) for r in late_rows[:2])),
    "ingest-patterns shows the first two periods as measured",
)
check(shows("3-late/lookback/events.sql"), "ingest-patterns shows the lookback model as tested")

step("late data: a filter on the load time catches every late row")
loaded_at = Project("3-late/loaded-at/events.sql")
run_deliveries(loaded_at, EVENTS)
check(failing(compare_periods(loaded_at, SOURCE_EVENTS, TARGET_EVENTS)) == [], "every day matches after four deliveries")
check(shows("3-late/loaded-at/events.sql"), "ingest-patterns shows the load-time model as tested")

# ------------------------------------------------------------------ backfill
step("backfill: microbatch's lookback counts back from today, so late rows in March stay missing")
batch = Project("3-late/microbatch/events.sql")
for delivery in EVENTS[:3]:
    batch.load("events", delivery)
code, output = batch.dbt("run", "--event-time-start", "2026-03-01", "--event-time-end", "2026-03-09")
check(code == 0 and len(batch.batches()) == 8, "the first build with an explicit window runs 8 daily batches")
batch.load("events", EVENTS[3])
code, output = batch.dbt("run")
first_batch = batch.batches()[0][0]
check(code == 0 and first_batch > "2026-03-31", f"a plain run builds batches from {first_batch}, near today, not March")
missed = failing(compare_periods(batch, SOURCE_EVENTS, TARGET_EVENTS))
check(missed == [("2026-03-01", 1, 0, 0), ("2026-03-09", 1, 0, 0)], "compare-periods names the two days that missed e7 and e8")
code, output = batch.dbt("run", "--full-refresh")
check(code == 0 and batch.batches()[0][0] == first_batch, "--full-refresh with full_refresh=false runs the same plain batches")

step("backfill: one partition first, checked, then the rest of the window")
code, output = batch.dbt("run", "--event-time-start", "2026-03-01", "--event-time-end", "2026-03-02")
check(code == 0 and batch.batches() == [["2026-03-01", "2026-03-02"]], "the backfill runs exactly the batch for 2026-03-01")
missed = failing(compare_periods(batch, SOURCE_EVENTS, TARGET_EVENTS))
check(missed == [("2026-03-09", 1, 0, 0)], "2026-03-01 now matches; 2026-03-09 is still missing")
code, output = batch.dbt("run", "--event-time-start", "2026-03-09", "--event-time-end", "2026-03-10")
log = compare_periods(batch, SOURCE_EVENTS, TARGET_EVENTS)
check(code == 0 and failing(log) == [], "after the second batch every day matches")
check(shows("3-late/microbatch/events.sql"), "ingest-patterns shows the microbatch model as tested")

# ----------------------------------------------------------------------- cdc
CHANGES = [
    [
        ("o1", "I", 10, "placed", 100, "2026-03-02 00:00:00"),
        ("o2", "I", 20, "placed", 200, "2026-03-02 00:00:00"),
        ("o3", "I", 30, "placed", 300, "2026-03-02 00:00:00"),
    ],
    [
        ("o1", "U", 40, "shipped", 100, "2026-03-03 00:00:00"),
        ("o2", "D", 50, None, None, "2026-03-03 00:00:00"),
        # Two updates to o3 land in the opposite order of their commits.
        ("o3", "U", 70, "shipped", 330, "2026-03-03 00:00:01"),
        ("o3", "U", 60, "packed", 310, "2026-03-03 00:00:02"),
    ],
    [
        # Changes committed before the last delivery's, delivered a day late.
        ("o1", "U", 35, "placed", 120, "2026-03-04 00:00:00"),
        ("o2", "U", 45, "placed", 210, "2026-03-04 00:00:00"),
        ("o4", "I", 80, "placed", 400, "2026-03-04 00:00:00"),
    ],
]


def source_state():
    """The application table after every change, applied in commit order."""
    state = {}
    for order_id, op, _seq, status, amount, _ in sorted((r for d in CHANGES for r in d), key=lambda r: r[2]):
        if op == "D":
            state.pop(order_id, None)
        else:
            state[order_id] = (status, amount)
    return state


def cdc_run(*models, view="dev.orders"):
    project = Project(*models)
    for delivery in CHANGES:
        project.load("order_changes", delivery)
        code, output = project.dbt("run")
        assert code == 0, output
    built = {r["order_id"]: (r["status"], r["amount"]) for r in project.query(f"select * from {view}")}
    print(f"  built:  {dict(sorted(built.items()))}")
    return project, built


expected = source_state()
print(f"\n  source: {dict(sorted(expected.items()))}")

step("cdc: ordering by arrival and ignoring the operation leave three wrong orders")
_, built = cdc_run("4-cdc/naive/orders.sql")
wrong = sorted(k for k in expected.keys() | built.keys() if expected.get(k) != built.get(k))
check(wrong == ["o1", "o2", "o3"], "o1 holds a stale update, o2 is not deleted, o3 holds the older of two updates")
check(
    says(
        f"`{built['o3'][0]} {built['o3'][1]}` instead of `{expected['o3'][0]} {expected['o3'][1]}`",
        f"`{built['o1'][0]} {built['o1'][1]}` instead of `{expected['o1'][0]} {expected['o1'][1]}`",
        f"the same {NUMBER_WORDS[sum(len(d) for d in CHANGES)]} changes",
    ),
    "ingest-patterns states the wrong values as measured",
)

step("cdc: a hard delete lets a stale update bring the deleted order back")
_, built = cdc_run("4-cdc/hard-delete/orders.sql")
wrong = sorted(k for k in expected.keys() | built.keys() if expected.get(k) != built.get(k))
check(wrong == ["o2"] and built["o2"] == ("placed", 210), "o2 is back, with the update committed before its delete")
check(says("brought `o2` back as `placed 210`"), "ingest-patterns states it as measured")

step("cdc: tombstones ordered by the change sequence match the source database")
cdc, built = cdc_run("4-cdc/tombstone/orders.sql", "4-cdc/tombstone/orders_current.sql", view="dev.orders_current")
check(built == expected, "orders_current equals the source table")
tombstone = cdc.query("select order_id, is_deleted, change_seq from dev.orders where is_deleted")
check(tombstone == [{"order_id": "o2", "is_deleted": True, "change_seq": 50}], "o2 stays as a tombstone with its delete's sequence")
code, output = cdc.dbt("run")
check(code == 0 and cdc.query("select count(*) as n from dev.orders")[0]["n"] == 4, "a rerun with no new changes keeps 4 rows")
cdc.dbt("run", "--target", "rebuild")
columns = "order_id, is_deleted, status, amount, change_seq"
row = same_result(cdc, f"select {columns} from dev.orders", f"select {columns} from rebuild.orders", columns)
check(row["ok"] == 1, "the incremental build equals a full refresh")
check(shows("4-cdc/tombstone/orders.sql"), "ingest-patterns shows the tombstone model as tested")

# -------------------------------------------------------------- schema drift
step("schema drift: on_schema_change decides whether a new column fails, vanishes, or lands")
drift = Project("1-incremental/merge/orders.sql")
drift.load("orders", ORDERS_1)
drift.dbt("run")
drift.execute("alter table raw.orders add column coupon_code varchar")
drift.load("orders", [("o1", "shipped", 100, "2026-03-02 09:00", "2026-03-03 01:00", "SPRING")])
model = (FIXTURE / "scenarios/5-schema/orders.sql").read_text()
results = {}
for label, strategy, setting in [
    ("ignore, merge", "merge", "ignore"),
    ("ignore, delete+insert", "delete+insert", "ignore"),
    ("fail", "merge", "fail"),
    ("append_new_columns", "merge", "append_new_columns"),
]:
    variant = model.replace("on_schema_change='fail'", f"on_schema_change='{setting}'")
    variant = variant.replace("incremental_strategy='merge'", f"incremental_strategy='{strategy}'")
    (drift.root / "models/orders.sql").write_text(variant)
    code, output = drift.dbt("run")
    columns = [r["column_name"] for r in drift.query(
        "select column_name from information_schema.columns where table_schema = 'dev' and table_name = 'orders'"
    )]
    o1 = drift.query("select status from dev.orders where order_id = 'o1'")[0]["status"]
    results[label] = (code, "coupon_code" in columns, o1, output)
    print(f"  {label}: exit {code}, coupon_code in table: {'coupon_code' in columns}, o1 {o1}")
binder = lines(results["ignore, merge"][3], "Binder Error")
check(
    results["ignore, merge"][:3] == (1, False, "placed") and binder
    == ['Binder Error: Table "orders" does not have a column with name "coupon_code"'],
    "ignore on dbt-duckdb's merge fails with a Binder Error and loads nothing",
)
check(
    results["ignore, delete+insert"][:3] == (0, False, "shipped"),
    "ignore on delete+insert exits 0, loads o1's update, and drops coupon_code without a word",
)
check(results["fail"][:2] == (1, False), "fail exits 1 and changes nothing")
schema_error = lines(results["fail"][3], "The source and target schemas on this incremental model are out of sync")
check(len(schema_error) == 1, "dbt names the cause")
check(results["append_new_columns"][:2] == (0, True), "append_new_columns exits 0 and adds coupon_code")
check(says(binder[0], schema_error[0]), "ingest-patterns quotes both errors")
coupons = {r["order_id"]: r["coupon_code"] for r in drift.query("select order_id, coupon_code from dev.orders")}
check(coupons == {"o1": "SPRING", "o2": None, "o3": None}, "rows written before the change hold null, not their value")

# ---------------------------------------------------------------- dead letter
T1, T2 = "2026-03-02 01:00", "2026-03-03 01:00"
LANDED_1 = [
    ("o1", "placed", "100", "2026-03-01 10:00", T1),
    ("o2", "placed", "200", "2026-03-01 11:00", T1),
    ("o3", "placed", "300", "2026-03-01 12:00", T1),
]
# Twelve rows pass. Three do not: an amount that is not a number, a status the
# rules do not know yet, and a row with no order_id.
LANDED_2 = (
    [("o1", "shipped", "100", "2026-03-02 09:00", T2)]
    + [(f"g{i}", "placed", str(100 + i), "2026-03-02 08:00", T2) for i in range(1, 12)]
    + [
        ("o4", "placed", "12x", "2026-03-02 10:00", T2),
        ("o5", "returned", "500", "2026-03-02 11:00", T2),
        (None, "placed", "999", "2026-03-02 12:00", T2),
    ]
)
CLEAN_ROWS = 3 + 11  # o1, o2, o3, g1..g11
DL_MODELS = (
    "6-dead-letter/stg_orders_checked.sql",
    "6-dead-letter/orders.sql",
    "6-dead-letter/orders_dead_letter.sql",
    "6-dead-letter/orders_dead_letter_open.sql",
    "6-dead-letter/tests/dead_letter_budget.sql",
)
ORDERS_OUT = "order_id, status, amount, updated_at"


def replay(project, loaded_at, reason):
    sql = (FIXTURE / "scenarios/6-dead-letter/replay.sql").read_text()
    project.execute(sql.replace("{{loaded_at}}", loaded_at).replace("{{reason}}", reason))


step("dead letter: one row that does not parse stops a fail-fast load, and the good rows wait with it")
failfast = Project("6-dead-letter/fail-fast/orders.sql")
failfast.load("orders_landed", LANDED_1)
code, output = failfast.dbt("run")
check(code == 0, "the first delivery loads")
failfast.load("orders_landed", LANDED_2)
code, output = failfast.dbt("run")
conversion = lines(output, "Conversion Error")
check(code == 1 and len(conversion) == 1, "the second delivery fails with a conversion error")
check(says(conversion[0], "none of the 12 good rows loaded", "the next run failed the same way"), "ingest-patterns quotes the error and what it cost")
check(
    failfast.query("select count(*) as n from dev.orders")[0]["n"] == 3
    and failfast.query("select status from dev.orders where order_id = 'o1'")[0]["status"] == "placed",
    "none of the 12 good rows loaded: the table holds the first delivery's 3 rows and o1 is still placed",
)
code, output = failfast.dbt("run")
check(code == 1, "the next run fails the same way until someone edits the raw table")

step("dead letter: filtering the bad rows out keeps the load running and leaves no trace of them")
filtered = Project("6-dead-letter/filter-only/orders.sql")
filtered.load("orders_landed", LANDED_1)
filtered.dbt("run")
filtered.load("orders_landed", LANDED_2)
code, output = filtered.dbt("run")
keys = {r["order_id"] for r in filtered.query("select order_id from dev.orders")}
check(code == 0 and len(keys) == CLEAN_ROWS, f"the run exits 0 and the table holds the {CLEAN_ROWS} good keys")
check(not ({"o4", "o5"} & keys), "o4 and o5 are in no table, and nothing says why or that they existed")

step("dead letter: quarantining keeps good rows loading and keeps the bad ones with their reason")
dl = Project(*DL_MODELS)
dl.load("orders_landed", LANDED_1)
code, output = dl.dbt("build")
check(code == 0, "the first delivery builds, and the dead-letter table exists empty")
check(dl.query("select count(*) as n from dev.orders_dead_letter")[0]["n"] == 0, "no entry yet")
dl.load("orders_landed", LANDED_2)
code, output = dl.dbt("build")
lines(output, "dead_letter_budget")
check(code == 0, "the delivery with 3 bad rows out of 15 builds with exit 0")
rows = {r["order_id"]: r["status"] for r in dl.query("select order_id, status from dev.orders")}
check(len(rows) == CLEAN_ROWS and rows["o1"] == "shipped", "the 12 good rows loaded: 14 keys, and o1 is shipped")
entries = {
    str(r["order_id"]): (r["reject_reason"], r["amount"], r["status"])
    for r in dl.query("select * from dev.orders_dead_letter")
}
print(f"  dead letter: {entries}")
check(
    entries
    == {
        "o4": ("amount is not an integer", "12x", "placed"),
        "o5": ("status is not allowed", "500", "returned"),
        "None": ("order_id is missing", "999", "placed"),
    },
    "each bad row is quarantined with its original values and the first rule it broke",
)
stamps = dl.query("select count(*) as n from dev.orders_dead_letter where failed_at is not null and _loaded_at = timestamp '2026-03-03 01:00'")
check(stamps[0]["n"] == 3, "every entry carries its failure time and the load time of the delivery")
failed_before = dl.query("select dead_letter_id, failed_at from dev.orders_dead_letter order by 1")
code, output = dl.dbt("build")
check(code == 0 and dl.query("select dead_letter_id, failed_at from dev.orders_dead_letter order by 1") == failed_before, "a rerun with no new rows adds no entry and leaves every failed_at as it was")
code, output = dl.dbt("build", "--target", "rebuild")
row = same_result(dl, f"select {ORDERS_OUT} from dev.orders", f"select {ORDERS_OUT} from rebuild.orders", ORDERS_OUT)
check(code == 0 and row["ok"] == 1, "the clean table equals a full refresh")
row = same_result(
    dl,
    "select record_id, reject_reason from dev.orders_dead_letter",
    "select record_id, reject_reason from rebuild.orders_dead_letter",
    "record_id, reject_reason",
)
check(row["ok"] == 1, "the dead-letter table equals a full refresh")
check(says("`o4` `amount is not an integer`", "`o5` `status is not allowed`", "`order_id is missing`"), "ingest-patterns names the three reasons as measured")
check(shows("6-dead-letter/stg_orders_checked.sql"), "ingest-patterns shows the checking view as tested")
check(shows("6-dead-letter/orders.sql"), "ingest-patterns shows the clean model as tested")
check(shows("6-dead-letter/orders_dead_letter.sql"), "ingest-patterns shows the dead-letter model as tested")
check(shows("6-dead-letter/orders_dead_letter_open.sql"), "ingest-patterns shows the open view as tested")
check(shows("6-dead-letter/replay.sql"), "ingest-patterns shows the replay statement as tested")
check(shows("6-dead-letter/tests/dead_letter_budget.sql"), "ingest-patterns shows the budget test as tested")

step("dead letter: an empty dead-letter table with max() alone ignores every later rejection")
empty = Project(*DL_MODELS)
text = (empty.root / "models/orders_dead_letter.sql").read_text()
guard = "select coalesce(max(_loaded_at), timestamp '1900-01-01') from"
assert guard in text
(empty.root / "models/orders_dead_letter.sql").write_text(text.replace(guard, "select max(_loaded_at) from"))
empty.load("orders_landed", LANDED_1)
empty.dbt("build")
empty.load("orders_landed", LANDED_2)
code, output = empty.dbt("build")
check(
    code == 0 and empty.query("select count(*) as n from dev.orders_dead_letter")[0]["n"] == 0,
    "with max() alone, the 3 bad rows are in no table: the filter compares with null",
)
check(says("`coalesce(max(_loaded_at), timestamp '1900-01-01')`"), "ingest-patterns names the guard")

step("dead letter: a first delivery of only bad rows leaves the clean table empty, and the next good delivery must load")
ALL_BAD = [("b1", "placed", "x1", "2026-03-01 10:00", T1), ("b2", "placed", "x2", "2026-03-01 11:00", T1)]
GOOD_NEXT = [("c1", "placed", "100", "2026-03-02 10:00", T2), ("c2", "placed", "200", "2026-03-02 11:00", T2)]
firstbad = Project(*DL_MODELS)
firstbad.load("orders_landed", ALL_BAD)
code, output = firstbad.dbt("build")
check(code == 1 and firstbad.query("select count(*) as n from dev.orders")[0]["n"] == 0, "an all-bad first delivery fails the budget and leaves orders empty")
firstbad.load("orders_landed", GOOD_NEXT)
code, output = firstbad.dbt("build", "--vars", "{dead_letter_max_open: 50, dead_letter_max_share: 1.0}")
check(code == 0 and {r["order_id"] for r in firstbad.query("select order_id from dev.orders")} == {"c1", "c2"}, "the next good delivery loads into the empty clean table")
nomax = Project(*DL_MODELS)
text = (nomax.root / "models/orders.sql").read_text()
guard = "select coalesce(max(_loaded_at), timestamp '1900-01-01') from"
assert guard in text
(nomax.root / "models/orders.sql").write_text(text.replace(guard, "select max(_loaded_at) from"))
nomax.load("orders_landed", ALL_BAD)
nomax.dbt("build")
nomax.load("orders_landed", GOOD_NEXT)
code, output = nomax.dbt("build", "--vars", "{dead_letter_max_open: 50, dead_letter_max_share: 1.0}")
check(code == 0 and nomax.query("select count(*) as n from dev.orders")[0]["n"] == 0, "with max() alone in the clean model, the good delivery exits 0 and orders stays empty")
check(says("the same `coalesce`"), "ingest-patterns names the guard for the clean model")

step("dead letter: a rule fix alone changes nothing; a replay sends the rows through the normal path")
dl.load("orders_landed", [("o2", "shipped", "200", "2026-03-03 09:00", "2026-03-04 01:00")])
code, output = dl.dbt("build")
check(code == 0 and dl.query("select status from dev.orders where order_id = 'o2'") == [{"status": "shipped"}], "a clean delivery after the bad one loads: the high-water mark moves past it")
reason = "status is not allowed"
strict = (dl.root / "models/stg_orders_checked.sql").read_text()
assert "'cancelled', 'refunded')" in strict
(dl.root / "models/stg_orders_checked.sql").write_text(strict.replace("'cancelled', 'refunded')", "'cancelled', 'refunded', 'returned')"))
code, output = dl.dbt("build")
check(code == 0 and "o5" not in {r["order_id"] for r in dl.query("select order_id from dev.orders")}, "after the rule fix, o5 is still not in the table: its delivery is older than the table's newest load")
check("o5" in {r["order_id"] for r in dl.query("select * from dev.orders_dead_letter_open")}, "and o5 is still open")
replay(dl, "2026-03-05 01:00", reason)
code, output = dl.dbt("build")
o5 = dl.query("select status, amount from dev.orders where order_id = 'o5'")
check(code == 0 and o5 == [{"status": "returned", "amount": 500}], "after the replay, o5 is in the table as returned 500")
open_now = {r["order_id"]: r["reject_reason"] for r in dl.query("select * from dev.orders_dead_letter_open")}
check(open_now == {"o4": "amount is not an integer", None: "order_id is missing"}, "o5 is no longer open; o4 and the row with no key are")
check(dl.query("select count(*) as n from dev.orders_dead_letter")[0]["n"] == 3, "no new entry: the replayed row passed")

step("dead letter: replaying rows nothing has fixed adds an attempt, not an open entry, and trips the budget")
replay(dl, "2026-03-06 01:00", "amount is not an integer")
code, output = dl.dbt("build")
breach = lines(output, "FAIL 1 dead_letter_budget")
state = {r["order_id"]: (r["attempts"], r["reject_reason"]) for r in dl.query("select * from dev.orders_dead_letter_open")}
print(f"  open: {state}")
check(code == 1 and len(breach) == 1, "the replay delivery is 1 row, all rejected, so dead_letter_budget fails")
check(
    state == {"o4": (2, "amount is not an integer"), None: (1, "order_id is missing")},
    "o4 has 2 attempts, and there are still 2 open entries, not 3",
)
check(dl.query("select count(*) as n from dev.orders_dead_letter")[0]["n"] == 4, "the dead-letter table holds 4 entries, one per attempt")
check(says("(`o4` at 2 attempts, still 2 open entries, not 3)", "put `o5` in the table as `returned 500`"), "ingest-patterns states the replay results as measured")

step("dead letter: a corrected resend resolves an entry by its key; a discard closes one nothing can fix")
dl.load("orders_landed", [("o4", "placed", "400", "2026-03-02 10:00", "2026-03-07 01:00")])
code, output = dl.dbt("build")
check(code == 0 and dl.query("select amount from dev.orders where order_id = 'o4'") == [{"amount": 400}], "o4 loads with its corrected amount")
open_now = {r["order_id"]: r["record_id"] for r in dl.query("select * from dev.orders_dead_letter_open")}
check(list(open_now) == [None], "only the row with no order_id is open")
dl.execute(
    "insert into raw.dead_letter_discards"
    " select record_id, 'no key, the producer confirmed the row is a test', timestamp '2026-03-07 02:00'"
    " from dev.orders_dead_letter_open"
)
code, output = dl.dbt("build")
check(code == 0 and dl.query("select count(*) as n from dev.orders_dead_letter_open")[0]["n"] == 0, "after the discard, no entry is open")
check(dl.query("select count(*) as n from dev.orders_dead_letter")[0]["n"] == 4, "the discarded row stays in the dead-letter table")

step("dead letter: the budget fails the build on a cap breach and on a delivery that is mostly bad")
cap_project = Project(*DL_MODELS)
cap_project.load("orders_landed", LANDED_1)
cap_project.dbt("build")
cap_project.load("orders_landed", LANDED_2)
code, output = cap_project.dbt("build", "--vars", "{dead_letter_max_open: 2}")
breach = lines(output, "FAIL 1 dead_letter_budget", "Got 1 result")
check(code == 1 and len(breach) == 2, "with a cap of 2, the 3 open entries fail dead_letter_budget")
budget_rows = cap_project.query("select * from dev.orders_dead_letter")
check(len(budget_rows) == 3, "the entries were written before the test failed")
bad_delivery = [(f"x{i}", "placed", f"{i},200", "2026-03-04 08:00", "2026-03-08 01:00") for i in range(1, 6)]
dl.load("orders_landed", bad_delivery)
code, output = dl.dbt("build")
breach = lines(output, "FAIL 1 dead_letter_budget", "Got 1 result")
check(code == 1 and len(breach) == 2, "a delivery of 5 rows that all fail the rules fails dead_letter_budget at the default limit")
check(
    dl.query("select count(*) as n from dev.orders_dead_letter_open")[0]["n"] == 5
    and dl.query("select count(*) as n from dev.orders")[0]["n"] == CLEAN_ROWS + 2,
    "the 5 rows are quarantined, and the table holds the 16 keys it held before",
)
breaches = dl.query(
    "select breach, observed, of_total from (" + (dl.root / "tests/dead_letter_budget.sql").read_text().replace(
        "{{ ref('stg_orders_checked') }}", "dev.stg_orders_checked").replace(
        "{{ ref('orders_dead_letter_open') }}", "dev.orders_dead_letter_open").replace(
        "{{ var('dead_letter_max_share', 0.25) }}", "0.25").replace(
        "{{ var('dead_letter_max_open', 50) }}", "50") + ") as t"
)
print(f"  breach: {breaches}")
check(breaches == [{"breach": "newest delivery over the share limit", "observed": 5, "of_total": 5}], "the test returns the share breach: 5 of 5")
check(says("`FAIL 1 dead_letter_budget`", "`Got 1 result, configured to fail if != 0`", "(the test returned 5 rejected of 5 received)"), "ingest-patterns quotes both breaches")

print()
if failures:
    print(f"{len(failures)} check(s) failed:")
    for failure in failures:
        print(f"  - {failure}")
    sys.exit(1)
print("all ingest scenarios passed")
shutil.rmtree(WORK)
