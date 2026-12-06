"""Check a dbt project against modeling-conventions: layers, names, what each
layer may read, conformed dimensions, and the description standard.

Reads dbt's target/manifest.json (models, their folders, parents, and the
descriptions in YAML) and target/catalog.json (the columns the warehouse
actually built), so a column added in SQL without a YAML entry is caught. Run
`dbt docs generate` first; it writes both files.

    dbt docs generate
    python check_conventions.py [project_dir]

A model's layer is the first folder under its model path: `staging`,
`intermediate`, or `marts`. A staging model whose name starts with `base_` is
a base model: it combines source tables before the one staging model that
reads it. What each node may read:

  base          sources, seeds, and snapshots
  staging       sources, seeds, snapshots, and base models
  intermediate  staging and intermediate models
  marts         staging, intermediate, and marts models
  snapshot      sources, seeds, and ephemeral staging models

Names: a staging model starts with `stg_` (or `base_`), an intermediate model
with `int_`, and a mart with none of these.

A mart whose meta says `conformed: true` is a shared dimension, and its meta
names the entity it is the dimension of, as the source tables (`shop.customers`)
or seeds the entity comes from: `entity: [shop.customers]`. A mart that is not
a shared dimension, and reads a staging model built from an entity's source or
seed, rebuilds that dimension: it is reported, and should read the dimension
instead. A staging model built from another source (orders) stays readable,
even when the dimension also uses it for an attribute. A shared dimension
without `entity`, or whose entity is not among the sources it is built from,
is reported.

Descriptions: every model, snapshot, and source table has one; a model's says
its grain with the words "one row per"; and every column the warehouse built
for a model or a snapshot has one, except the columns dbt adds to snapshots,
which are exempt on snapshots only.

The check fails closed. A model or snapshot that is declared but missing from
the catalog is reported, because its columns cannot be checked; ephemeral
models are skipped, since they build nothing. A catalog with no node at all
exits 2.

Only the project's own nodes are checked: models, snapshots, and sources from
installed packages (dbt deps) are skipped, though a project model that reads
one is still checked against its layer.

Prints one line per finding and exits 0 when there is none, 1 when there are
findings, and 2 when an artifact is missing, is not valid JSON, or the catalog
is empty.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

LAYERS = ("staging", "intermediate", "marts")
PREFIX = {"staging": ("stg_", "base_"), "intermediate": ("int_",)}
BASE = "base_"
MAY_READ = {
    "base": {"source", "seed", "snapshot"},
    "staging": {"source", "seed", "snapshot", "base"},
    "intermediate": {"staging", "intermediate"},
    "marts": {"staging", "intermediate", "marts"},
    "snapshot": {"source", "seed", "ephemeral staging"},
}
DBT_COLUMNS = ("dbt_scd_id", "dbt_updated_at", "dbt_valid_from", "dbt_valid_to", "dbt_is_deleted")
GRAIN_WORDS = "one row per"


def meta(entry: dict) -> dict:
    """meta from config (dbt 1.10+) merged over the top-level key."""
    return {**(entry.get("meta") or {}), **((entry.get("config") or {}).get("meta") or {})}


def materialized(node: dict) -> str:
    return (node.get("config") or {}).get("materialized") or ""


def layer_of(node: dict) -> str:
    """The first folder under the model path, or "" for a model outside every layer."""
    fqn = node.get("fqn") or []
    folder = fqn[1] if len(fqn) > 2 else ""
    return folder if folder in LAYERS else ""


def role_of(node: dict) -> str:
    """The layer, with a base model under staging told apart as "base"."""
    layer = layer_of(node)
    return "base" if layer == "staging" and node.get("name", "").startswith(BASE) else layer


def kind_of(unique_id: str, nodes: dict) -> str:
    """What a parent is, in the words of MAY_READ."""
    resource = unique_id.split(".", 1)[0]
    if resource in ("source", "seed", "snapshot"):
        return resource
    node = nodes.get(unique_id, {})
    layer = role_of(node) or "no layer"
    return f"ephemeral {layer}" if materialized(node) == "ephemeral" else layer


def reads(node: dict) -> list[str]:
    return sorted(set((node.get("depends_on") or {}).get("nodes") or []))


def layer_findings(nodes: dict, every: dict) -> list[str]:
    out = []
    for unique_id in sorted(nodes):
        node = nodes[unique_id]
        resource = node.get("resource_type")
        if resource not in ("model", "snapshot"):
            continue
        if resource == "model":
            layer = layer_of(node)
            if not layer:
                out.append(f"NO_LAYER {unique_id} is not under staging/, intermediate/, or marts/")
                continue
            name = node.get("name", "")
            want = PREFIX.get(layer)
            if want and not name.startswith(want):
                out.append(f"NAMING {unique_id} is in {layer} and does not start with {' or '.join(want)}")
            if not want and name.startswith(tuple(p for ps in PREFIX.values() for p in ps)):
                out.append(f"NAMING {unique_id} is in {layer} and starts with a staging or intermediate prefix")
            layer = role_of(node)
            allowed = MAY_READ[layer]
        else:
            layer = "snapshot"
            allowed = MAY_READ["snapshot"]
        for parent in reads(node):
            kind = kind_of(parent, every)
            if kind not in allowed and kind.removeprefix("ephemeral ") not in allowed:
                out.append(f"LAYER {unique_id} ({layer}) reads {parent} ({kind})")
    return out


def roots(unique_id: str, nodes: dict, seen: set | None = None) -> set[str]:
    """The sources and seeds a node is built from, through every ancestor."""
    seen = set() if seen is None else seen
    if unique_id in seen:
        return set()
    seen.add(unique_id)
    if unique_id.split(".", 1)[0] in ("source", "seed"):
        return {unique_id}
    found = set()
    for parent in reads(nodes.get(unique_id, {})):
        found |= roots(parent, nodes, seen)
    return found


def root_name(unique_id: str) -> str:
    """`shop.customers` for source.<package>.shop.customers, the seed's name for a seed."""
    return ".".join(unique_id.split(".")[2:])


def dimension_findings(nodes: dict, every: dict) -> list[str]:
    out = []
    marts = {u: n for u, n in nodes.items() if n.get("resource_type") == "model" and layer_of(n) == "marts"}
    dimensions = sorted(u for u, n in marts.items() if meta(n).get("conformed") is True)
    entity = {}
    for dim_id in dimensions:
        declared = meta(marts[dim_id]).get("entity")
        declared = [declared] if isinstance(declared, str) else list(declared or [])
        upstream = {root_name(r): r for r in roots(dim_id, every)}
        if not declared:
            out.append(f"NO_ENTITY {dim_id} is conformed but its meta has no entity: name the source tables or "
                       f"seeds it is the dimension of, from {sorted(upstream)}")
        for name in declared:
            if name not in upstream:
                out.append(f"ENTITY_NOT_UPSTREAM {dim_id} declares entity {name}, which it is not built from: "
                           f"{sorted(upstream)}")
        entity[dim_id] = {upstream[name] for name in declared if name in upstream}
    for mart_id in sorted(set(marts) - set(dimensions)):
        for parent in reads(marts[mart_id]):
            if kind_of(parent, every).removeprefix("ephemeral ") != "staging":
                continue
            built_from = roots(parent, every)
            rebuilt = [dim_id for dim_id in dimensions if built_from & entity[dim_id]]
            if rebuilt:
                out.append(f"BYPASSES_DIMENSION {mart_id} reads {parent}, built from the same source as the "
                           f"conformed {', '.join(rebuilt)}: read the dimension instead")
    return out


def description_findings(manifest: dict, catalog: dict) -> list[str]:
    nodes = manifest.get("nodes", {})
    built = catalog.get("nodes", {})
    out = []
    for unique_id in sorted(manifest.get("sources", {})):
        if not (manifest["sources"][unique_id].get("description") or "").strip():
            out.append(f"UNDESCRIBED_SOURCE {unique_id}")
    for unique_id in sorted(nodes):
        node = nodes[unique_id]
        if node.get("resource_type") not in ("model", "snapshot"):
            continue
        description = (node.get("description") or "").strip()
        if not description:
            out.append(f"UNDESCRIBED_MODEL {unique_id}")
        elif node.get("resource_type") == "model" and GRAIN_WORDS not in description.lower():
            out.append(f"NO_GRAIN {unique_id}: the description does not say \"{GRAIN_WORDS} ...\"")
        if materialized(node) == "ephemeral":
            continue
        if unique_id not in built:
            out.append(f"NOT_IN_CATALOG {unique_id} is declared but not in the catalog: build it, then dbt docs generate")
            continue
        described = {name.lower(): (col.get("description") or "").strip() for name, col in node.get("columns", {}).items()}
        built_columns = [name.lower() for name in built[unique_id].get("columns", {})]
        for column in built_columns:
            if node.get("resource_type") == "snapshot" and column in DBT_COLUMNS:
                continue
            if not described.get(column):
                out.append(f"UNDESCRIBED_COLUMN {unique_id}.{column}")
        for column in sorted(set(described) - set(built_columns)):
            out.append(f"NOT_BUILT {unique_id}.{column} is described but not in the built table")
    return out


def own(manifest: dict) -> dict:
    """The manifest with only the root project's nodes and sources to check; every node stays readable as a parent."""
    project = (manifest.get("metadata") or {}).get("project_name")
    if not project:
        return manifest
    keep = lambda entries: {u: n for u, n in entries.items() if n.get("package_name") == project}  # noqa: E731
    return {**manifest, "nodes": keep(manifest.get("nodes", {})), "sources": keep(manifest.get("sources", {})),
            "all_nodes": manifest.get("nodes", {})}


def findings(manifest: dict, catalog: dict) -> list[str]:
    mine = own(manifest)
    every = mine.get("all_nodes", mine.get("nodes", {}))
    checked = {u: every[u] for u in mine.get("nodes", {})}
    return (layer_findings(checked, every) + dimension_findings(checked, every)
            + description_findings(mine, catalog))


def main() -> int:
    project = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
    try:
        manifest = json.loads((project / "target/manifest.json").read_text(encoding="utf-8"))
        catalog = json.loads((project / "target/catalog.json").read_text(encoding="utf-8"))
    except FileNotFoundError as missing:
        print(f"MISSING {missing.filename}: run `dbt docs generate` first")
        return 2
    except json.JSONDecodeError as broken:
        print(f"INVALID_JSON an artifact under target/ is not valid JSON ({broken}): run `dbt docs generate` again")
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
