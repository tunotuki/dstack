# dstack

A skill stack for data engineers, for [Claude Code](https://code.claude.com). dstack is a fork of [pstack-claude](https://github.com/michael-denyer/pstack-claude) (Michael Denyer), which ports [pstack](https://github.com/backnotprop/pstack) by Lauren Tan (poteto) to Claude Code.

**Status: 0.1.0, the foundation.** This release is the fork cut down to Claude Code and renamed. The skills are still pstack-claude's general-purpose set. The data-engineering skills (definition and requirements grilling, test-first data work, schema diff, cost check, lineage impact, quality watch, SQL review) arrive in the next releases.

Tell `poteto-mode` your goal and it invokes the workflow that fits: reproduce and root-cause a bug, sketch a design with `architect`, race candidates in `arena`, review a diff with `interrogate`, cut prose with `unslop`.

## Install

Needs Claude Code 2.1.292 or later.

```text
/plugin marketplace add tunotuki/dstack
/plugin install dstack@dstack
```

Run `/dstack:setup-dstack` to choose models per role. Skills are namespaced: `/dstack:poteto-mode`, `/dstack:architect`, and so on. See the [reference](docs/reference.md) for the command table, the routing hook, and Windows notes.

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

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE). Copyright lines for Lauren Tan, Michael Denyer, Matt Pocock, and tunotuki are listed there. Imported Cursor skills keep their own licenses ([LICENSE-cursor-team-kit](LICENSE-cursor-team-kit), [LICENSE-thermos](LICENSE-thermos)). [NOTICE.md](NOTICE.md) records where each component comes from, pinned to upstream commits.
