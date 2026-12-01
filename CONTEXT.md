# CONTEXT — domain glossary

Names for the concepts this repo's design discussions keep reaching for. Architecture reviews use these terms; if a review needs a concept that isn't here, add it.

- **Build** — the Claude Code build: `.claude-plugin/marketplace.json` at the root and `plugins/dstack/.claude-plugin/plugin.json`. dstack has no other build.
- **Agent Skill** — one directory under `plugins/dstack/skills/` with portable `name` and `description` frontmatter.
- **Model policy** — the mapping from roles to model slugs. Defaults live in `plugins/dstack/models.json` and are stamped into each skill's Models section; the user's override sheet (`dstack-models.md`, written by `setup-dstack`) is the layer that adapts them at runtime.
- **Role** — a named unit of delegated work with its own model choice (`arena runners`, `swarm workers`). The role vocabulary lives in `models.json` and surfaces in `setup-dstack`'s sheet.
- **Panel** — the diverse-model panel that every role on the `panel` tier runs by default. One fact in `models.json`; the generator stamps every copy and fails on strays.
- **Generator** — `tools/generate.mjs`. Stamps facts from their single source into every committed copy and validates cross-file contracts. CI runs it with `--check` and fails on any stale copy.
- **Generator-owned copy** — a committed value written by the generator, such as a manifest version or Models section. Regeneration overwrites hand edits, and CI catches any difference.
- **VERSION** — the repo-root file holding the canonical plugin version. Releases edit it, add the matching `CHANGES.md` heading, and regenerate; plugin auto-update installs by this number.
- **Upstream** — pstack-claude at `abedb40` (0.9.162), the commit dstack forked from. dstack does not sync forward; its history is in [docs/UPSTREAM-CHANGES.md](docs/UPSTREAM-CHANGES.md) and its pins in [NOTICE.md](NOTICE.md).
- **Invariants** — layout and flag rules enforced inside `tools/generate.mjs` (`agentSkills`, `validatePluginLayout`); `tests/invariants.test.mjs` proves each can fail against fixture trees.
