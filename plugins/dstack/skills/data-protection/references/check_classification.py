"""Check that every built column carries a classification, that every model
names its audience, and that no model holds a column its audience may not see.

Reads dbt's target/manifest.json (what the YAML declares) and
target/catalog.json (what the warehouse actually built), so a column added in
SQL without a YAML entry is caught. Run `dbt docs generate` first; it writes
both files.

    dbt docs generate
    python check_classification.py [project_dir]

Column classification lives in the column's meta (`config: meta:
{classification: personal}`, or top-level `meta:` on older dbt). A model's,
snapshot's, or seed's audience lives in its meta (`audience: broad | analysts
| restricted`); values are compared exactly, so `Broad` is unknown. Sources
need no audience: they are the restricted raw layer. Columns dbt adds to
snapshots (dbt_scd_id, dbt_valid_from, ...) count as internal.

What each audience may hold:
  broad       public and internal
  analysts    public, internal, and personal (a keyed hash, not raw values)
  restricted  every class

The check fails closed. A model, snapshot, seed, or source that is declared
but missing from the catalog (not built, or built under another name) is
reported, because its columns cannot be checked; ephemeral models are
skipped, since they build nothing. A catalog with no node at all exits 2.

Prints one line per finding and exits 0 when there is none, 1 when there are
findings, and 2 when an artifact is missing or the catalog is empty.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

CLASSES = ("public", "internal", "personal", "sensitive")
ALLOWED = {
    "broad": ("public", "internal"),
    "analysts": ("public", "internal", "personal"),
    "restricted": CLASSES,
}
CHECKED = ("model", "snapshot", "seed", "source")
DBT_COLUMNS = ("dbt_scd_id", "dbt_updated_at", "dbt_valid_from", "dbt_valid_to", "dbt_is_deleted")


def meta(entry: dict) -> dict:
    """meta from config (dbt 1.10+) merged over the top-level key."""
    return {**(entry.get("meta") or {}), **((entry.get("config") or {}).get("meta") or {})}


def audience_of(unique_id: str, node: dict, out: list[str]) -> str:
    """The node's audience; a source counts as restricted. A missing or
    unknown value is reported, and "" returned so no exposure is judged on a
    guess (the finding already fails the check)."""
    if node.get("resource_type") == "source":
        return "restricted"
    value = meta(node).get("audience")
    if value is None:
        out.append(f"NO_AUDIENCE {unique_id}")
        return ""
    if value not in ALLOWED:
        out.append(f"UNKNOWN_AUDIENCE {unique_id} audience={value}")
        return ""
    return value


def findings(manifest: dict, catalog: dict) -> list[str]:
    declared = {**manifest.get("nodes", {}), **manifest.get("sources", {})}
    built = {**catalog.get("nodes", {}), **catalog.get("sources", {})}
    out = []
    for unique_id in sorted(declared):
        node = declared[unique_id]
        if node.get("resource_type") not in CHECKED:
            continue
        if (node.get("config") or {}).get("materialized") == "ephemeral":
            continue
        audience = audience_of(unique_id, node, out)
        if unique_id not in built:
            out.append(f"NOT_IN_CATALOG {unique_id} is declared but not in the catalog: build it, then dbt docs generate")
            continue
        classes = {name.lower(): meta(col).get("classification") for name, col in node.get("columns", {}).items()}
        built_columns = [name.lower() for name in built[unique_id].get("columns", {})]
        for column in built_columns:
            where = f"{unique_id}.{column}"
            klass = "internal" if column in DBT_COLUMNS else classes.get(column)
            if klass is None:
                out.append(f"UNCLASSIFIED {where}")
            elif klass not in CLASSES:
                out.append(f"UNKNOWN_CLASS {where} classification={klass}")
            elif audience and klass not in ALLOWED[audience]:
                out.append(f"EXPOSED {where} classification={klass} audience={audience}")
        for column in sorted(set(classes) - set(built_columns)):
            out.append(f"NOT_BUILT {unique_id}.{column} is declared but not in the built table")
    return out


def main() -> int:
    project = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
    try:
        manifest = json.loads((project / "target/manifest.json").read_text(encoding="utf-8"))
        catalog = json.loads((project / "target/catalog.json").read_text(encoding="utf-8"))
    except FileNotFoundError as missing:
        print(f"MISSING {missing.filename}: run `dbt docs generate` first")
        return 2
    if not catalog.get("nodes") and not catalog.get("sources"):
        print("EMPTY_CATALOG target/catalog.json lists no node: build the project, then run dbt docs generate")
        return 2
    found = findings(manifest, catalog)
    for line in found:
        print(line)
    print(f"{len(found)} finding(s)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
