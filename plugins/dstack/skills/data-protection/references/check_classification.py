"""Check that every built column carries a classification, and that no model
for a broad audience holds a personal or sensitive column.

Reads dbt's target/manifest.json (what the YAML declares) and
target/catalog.json (what the warehouse actually built), so a column added in
SQL without a YAML entry is caught. Run `dbt docs generate` first; it writes
both files.

    dbt docs generate
    python check_classification.py [project_dir]

Column classification lives in the column's meta (`config: meta:
{classification: personal}`, or top-level `meta:` on older dbt). A node's
audience lives in the node's meta (`audience: broad | analysts | restricted`).
Columns dbt adds to snapshots (dbt_scd_id, dbt_valid_from, ...) count as
internal.

Prints one line per finding and exits 0 when there is none, 1 when there are
findings, and 2 when the artifacts are missing.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

CLASSES = ("public", "internal", "personal", "sensitive")
NOT_FOR_BROAD = ("personal", "sensitive")
DBT_COLUMNS = ("dbt_scd_id", "dbt_updated_at", "dbt_valid_from", "dbt_valid_to", "dbt_is_deleted")


def meta(entry: dict) -> dict:
    """meta from config (dbt 1.10+) merged over the top-level key."""
    return {**(entry.get("meta") or {}), **((entry.get("config") or {}).get("meta") or {})}


def findings(manifest: dict, catalog: dict) -> list[str]:
    declared = {**manifest.get("nodes", {}), **manifest.get("sources", {})}
    built = {**catalog.get("nodes", {}), **catalog.get("sources", {})}
    out = []
    for unique_id in sorted(built):
        node = declared.get(unique_id)
        if node is None or node.get("resource_type") not in ("model", "snapshot", "source", "seed"):
            continue
        audience = meta(node).get("audience")
        classes = {name.lower(): meta(col).get("classification") for name, col in node.get("columns", {}).items()}
        built_columns = [name.lower() for name in built[unique_id].get("columns", {})]
        for column in built_columns:
            where = f"{unique_id}.{column}"
            klass = "internal" if column in DBT_COLUMNS else classes.get(column)
            if klass is None:
                out.append(f"UNCLASSIFIED {where}")
            elif klass not in CLASSES:
                out.append(f"UNKNOWN_CLASS {where} classification={klass}")
            elif audience == "broad" and klass in NOT_FOR_BROAD:
                out.append(f"EXPOSED {where} classification={klass} audience=broad")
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
    found = findings(manifest, catalog)
    for line in found:
        print(line)
    print(f"{len(found)} finding(s)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
