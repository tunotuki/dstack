# dstack

A skill stack for data engineers, for [Claude Code](https://code.claude.com). dstack is a fork of [pstack-claude](https://github.com/michael-denyer/pstack-claude) (Michael Denyer), which ports [pstack](https://github.com/backnotprop/pstack) by Lauren Tan (poteto) to Claude Code.

**Status: 0.5.0.** The fork is cut down to Claude Code and renamed, with the `de-mode` router, nine data-engineering principles, the grilling skills for requirements and metric definitions, and the skills that make a data change safe before it ships: `test-first-data`, `schema-diff`, `lineage-impact`, and `cost-check`. Quality watch and SQL review arrive in the next release.

Tell `de-mode` your goal and it invokes the workflow that fits: reproduce and root-cause a bug, sketch a design with `architect`, race candidates in `arena`, review a diff with `interrogate`, cut prose with `unslop`.

## Install

Needs Claude Code 2.1.292 or later.

```text
/plugin marketplace add tunotuki/dstack
/plugin install dstack@dstack
```

Run `/dstack:setup-dstack` to choose models per role. Skills are namespaced: `/dstack:de-mode`, `/dstack:architect`, and so on. See the [reference](docs/reference.md) for the command table, the routing hook, and Windows notes.

To try a checkout without installing it, validate the manifests and load it for one session:

```shell
claude plugin validate .
claude --plugin-dir ./plugins/dstack
```

## Develop

The checks run in a pinned container:

```shell
docker build -t dstack-test .
docker run --rm -v "$PWD:/w" -w /w dstack-test sh -c 'bun tools/generate.mjs --check && bun test tests/'
```

The data skills' dbt scenarios run on dbt Core with DuckDB in a second container. Each scenario fails first and then passes, as the skill prescribes:

```shell
docker build -t dstack-dbt tests/dbt
docker run --rm -v "$PWD:/w" -w /w dstack-dbt python tests/dbt/scenarios.py
```

Nothing in the tests runs against BigQuery. The BigQuery commands and queries in the skills come from Google's and dbt's documentation and dbt-bigquery's source, and each one says so.

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE). Copyright lines for Lauren Tan, Michael Denyer, Matt Pocock, and tunotuki are listed there. Imported skills keep their own licenses ([LICENSE-cursor-team-kit](LICENSE-cursor-team-kit), [LICENSE-thermos](LICENSE-thermos), [LICENSE-mattpocock-skills](LICENSE-mattpocock-skills)). [NOTICE.md](NOTICE.md) records where each component comes from, pinned to upstream commits.
