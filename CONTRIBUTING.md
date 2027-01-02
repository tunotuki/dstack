# Contributing

> **dstack is dormant since 2027-01-02.** The data skills are frozen: send a fix or an idea for them to [de-stack](https://github.com/tunotuki/de-stack). The code skills get no updates and have no successor. What follows describes how the repository worked, for anyone who resumes or forks it.

dstack is a fork of [pstack-claude](https://github.com/michael-denyer/pstack-claude) (pinned at `abedb40`), cut down to Claude Code. It does not sync forward from upstream; see [NOTICE.md](NOTICE.md) for the pins. [CONTEXT.md](CONTEXT.md) is the glossary for the terms below.

## Flow

Every change has an Issue, lands through a pull request, and passes CI. Do not push to `main`. Branch names read `<type>/<issue#>-<slug>`, and commits follow Conventional Commits and mention the Issue.

dstack is public. Keep employer-specific, customer-specific, and internal information out of every file, example, and commit. Test with synthetic data only.

## Before you open a PR

Run the generator and the tests in the pinned test image:

```shell
docker build -t dstack-test .
docker run --rm -v "$PWD:/w" -w /w dstack-test sh -c 'bun tools/generate.mjs && bun test tests/'
```

or with a local Bun 1.4.4:

```shell
bun install --frozen-lockfile
bun tools/generate.mjs
bun test tests/
```

The generator writes `VERSION` into the two Claude Code manifests, stamps model defaults from `plugins/dstack/models.json`, and copies the files in `PORTABLE_ASSETS` into the skills-only installation. It rejects missing Markdown links, links outside the skills tree, and instructions to open unreachable files. It checks for stray model names, requires a matching `CHANGES.md` heading, and enforces the layout rules:

- No `commands/` directory.
- No `disable-model-invocation` on a skill.
- Every `principle-*` leaf sets `user-invocable: false`.
- Plugin agents use their namespaced `dstack:<name>` names.

CI runs `bun tools/generate.mjs --check`, which writes nothing and fails naming each generated file that is stale, missing, or orphaned, so commit the generator's output.

When adding a skill, include `name` and `description` in its frontmatter. Public skills also need a row in the slash-command table in [docs/reference.md](docs/reference.md). The generator reports any skill missing a row or any row without a skill.

Change model defaults in `models.json`, never in a skill body. A role names a tier from `tiers` (`default`, `strongest`, `worker`, or `panel`), so moving a tier is one edit.

If you touched `skills/de-mode/scripts/`:

```shell
cd plugins/dstack/skills/de-mode/scripts
bun install --frozen-lockfile
bun run typecheck
bun test watch-pr
bunx prettier@3.6.2 --check .
```

If you touched a workflow, audit it before pushing:

```shell
uvx zizmor@1.29.0 --persona pedantic --min-severity low --collect all -- .
```

Check the plugin manifests with Claude Code itself:

```shell
claude plugin validate .
claude plugin validate ./plugins/dstack
```

## Things that will fail CI

- **A `plugins/dstack/commands/` directory.** Claude Code renders commands and user-invocable skills in the same slash menu, so a trampoline paired with its skill duplicates every `/dstack:<name>` row.
- **`disable-model-invocation` in a skill's frontmatter.** On a skill it makes the Skill tool refuse the invocation outright, which breaks the SessionStart mandate. The `principle-*` leaves use `user-invocable: false` instead.
- **Stale generated output.** Editing `VERSION` without regenerating, hand-editing a manifest's `version` field, or editing a generated section by hand all fail the `Generated files current` job.
- **Unresolved merge markers.** `bun tools/generate.mjs` fails on any line under `plugins/dstack` that starts with seven `<`, `|`, `=`, or `>` followed by a space or the line end.
- **A missing or escaping local Markdown link.** `tools/validate-skills.mjs` resolves bare, `./`, `../`, and reference-style targets against their Markdown file. Every local target must exist inside `plugins/dstack/skills`.
- **Prose naming a plugin file the install does not carry.** The same tool resolves every backticked relative path against its Markdown file and against the plugin root.
- **A shell script that fails shellcheck.** Every `.sh` file outside `node_modules` is linted at warning severity.
- **An action pinned to a tag.** Use the full 40-character commit SHA with a version comment.
- **A workflow file that fails `actionlint`.**
- **A failing Windows job.** The session hook and the worktree audit are tested on a Windows runner.

## SQL templates under `references/`

The first scenarios you write for a SQL template are the ones that broke earlier ones, before the happy path:

- a `NULL` in each column the query compares, joins, or sums;
- the first run, where every row is new (a "compare to previous" query must not flag them all);
- the same input sent twice, and an older version sent after a newer one;
- an empty period (no rows in the window), which must return zero rows or a zero count, not an error;
- a column or alias that is a reserved word in the target engine (BigQuery reserves `GROUPS`, for one). Run the SQL on the
  engine, or say `not run` for that engine.

## Releasing

Plugin auto-update installs **by version number**, not by tracking `main`. A skill fix merged without a version bump is inert on every installed copy.

So: any PR that changes skill behavior either bumps the version itself or is followed by a release PR that does. The bump is three steps: edit the root `VERSION` file, add a `CHANGES.md` entry under a `## <version> - <title>` heading describing what changed and why, and run `bun tools/generate.mjs` so the manifests follow.

## Commit and PR style

- Explain what changed and why. The diff already shows how.
- One concern per PR.
- Claim only what you verified, and name the check. "52/52 bun tests pass" beats "tests pass"; "did not run the behavioral leg" beats silence.

## Reporting bugs

Include the dstack version, the Claude Code version, and the reproduction steps. Reproduce the bug on the latest release before you file it. No release gets a fix while dstack is dormant. The [bug report form](.github/ISSUE_TEMPLATE/bug_report.yml) asks for each of these fields.
