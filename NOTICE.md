# NOTICE

dstack is a fork of upstream MIT-licensed work. The fork's modifications and additions are (c) 2026 tunotuki and are also released under the [MIT license](LICENSE). All upstream copyright notices and license terms are preserved. This is not legal advice.

## Lineage

dstack is a GitHub fork of `michael-denyer/pstack-claude`, which ports `pstack` by Lauren Tan (poteto) from Cursor to Claude Code. The pins below are the upstream commits dstack was taken from.

| Source | Role | Pinned commit | Copyright | License |
| --- | --- | --- | --- | --- |
| [michael-denyer/pstack-claude](https://github.com/michael-denyer/pstack-claude) | Direct fork source. Everything under `plugins/dstack/`, `tools/`, and `tests/` descends from it. | [`abedb40`](https://github.com/michael-denyer/pstack-claude/commit/abedb40100a6fab56f991bfcd76834a4d9191418) (release 0.9.162) | (c) 2026 Michael Denyer, over Lauren Tan's pstack | MIT, [LICENSE](LICENSE) |
| [backnotprop/pstack](https://github.com/backnotprop/pstack) | The pstack lineage that pstack-claude tracks. Read for reference. | [`a9eca6c`](https://github.com/backnotprop/pstack/commit/a9eca6cadf8a4f78eae1e8979bee5570e3ed89fd) | (c) 2026 Lauren Tan | MIT |
| [mattpocock/skills](https://github.com/mattpocock/skills) | Second source. `grilling` is imported from it unchanged, and `data-modeling-docs` and `definition-grill` are adapted from its `domain-modeling` and `grill-with-docs`. | [`fe3b143`](https://github.com/mattpocock/skills/commit/fe3b143d813e0d9f0b22531e4e4c5f239745d643) | (c) 2026 Matt Pocock | MIT |

Matt Pocock's copyright line is in [LICENSE](LICENSE), and his license is copied verbatim in [LICENSE-mattpocock-skills](LICENSE-mattpocock-skills). The components taken from his repository are listed in [Components from mattpocock/skills](#components-from-mattpocockskills).

## Components inherited from pstack-claude

| Component | Upstream | Copyright | License | License file |
| --- | --- | --- | --- | --- |
| `plugins/dstack/skills/de-mode/`, `plugins/dstack/skills/architect/`, `plugins/dstack/skills/arena/`, `plugins/dstack/skills/automate-me/`, `plugins/dstack/skills/figure-it-out/`, `plugins/dstack/skills/how/`, `plugins/dstack/skills/interrogate/`, `plugins/dstack/skills/reflect/`, `plugins/dstack/skills/show-me-your-work/`, `plugins/dstack/skills/tdd/`, `plugins/dstack/skills/typescript-best-practices/`, `plugins/dstack/skills/unslop/`, `plugins/dstack/skills/why/`, `plugins/dstack/skills/principle-*/`, `plugins/dstack/agents/de-agent.md` | [cursor/plugins/pstack @ e46364b](https://github.com/cursor/plugins/tree/e46364b8be46000b7df0f260550cd712afbb8d36/pstack) | (c) 2026 Lauren Tan | MIT | [LICENSE](LICENSE) |
| `plugins/dstack/skills/deslop/` | [cursor/plugins/cursor-team-kit/skills/deslop @ e46364b](https://github.com/cursor/plugins/tree/e46364b8be46000b7df0f260550cd712afbb8d36/cursor-team-kit/skills/deslop) | (c) 2026 Cursor | MIT | [LICENSE-cursor-team-kit](LICENSE-cursor-team-kit) |
| `plugins/dstack/skills/thermos/`, `plugins/dstack/skills/thermo-nuclear-review/`, `plugins/dstack/skills/thermo-nuclear-code-quality-review/`, `plugins/dstack/agents/thermo-nuclear-review-subagent.md`, `plugins/dstack/agents/thermo-nuclear-code-quality-review-subagent.md` | [cursor/plugins/thermos @ 118e73b](https://github.com/cursor/plugins/tree/118e73b0e196e4d49d5aade7ce6dd8985a621f68/thermos) | (c) 2026 Cursor | MIT | [LICENSE-thermos](LICENSE-thermos) |
| `plugins/dstack/skills/make-pr-easy-to-review/` | [cursor/plugins/cursor-team-kit/skills/make-pr-easy-to-review @ e46364b](https://github.com/cursor/plugins/tree/e46364b8be46000b7df0f260550cd712afbb8d36/cursor-team-kit/skills/make-pr-easy-to-review) | (c) 2026 Cursor | MIT | [LICENSE-cursor-team-kit](LICENSE-cursor-team-kit) |
| `plugins/dstack/skills/fix-ci/` | [cursor/plugins/cursor-team-kit/skills/fix-ci @ e46364b](https://github.com/cursor/plugins/tree/e46364b8be46000b7df0f260550cd712afbb8d36/cursor-team-kit/skills/fix-ci) | (c) 2026 Cursor | MIT | [LICENSE-cursor-team-kit](LICENSE-cursor-team-kit) |
| `plugins/dstack/skills/fix-merge-conflicts/` | [cursor/plugins/cursor-team-kit/skills/fix-merge-conflicts @ e46364b](https://github.com/cursor/plugins/tree/e46364b8be46000b7df0f260550cd712afbb8d36/cursor-team-kit/skills/fix-merge-conflicts) | (c) 2026 Cursor | MIT | [LICENSE-cursor-team-kit](LICENSE-cursor-team-kit) |
| `plugins/dstack/skills/get-pr-comments/` | [cursor/plugins/cursor-team-kit/skills/get-pr-comments @ e46364b](https://github.com/cursor/plugins/tree/e46364b8be46000b7df0f260550cd712afbb8d36/cursor-team-kit/skills/get-pr-comments) | (c) 2026 Cursor | MIT | [LICENSE-cursor-team-kit](LICENSE-cursor-team-kit) |
| `plugins/dstack/skills/what-did-i-get-done/` | [cursor/plugins/cursor-team-kit/skills/what-did-i-get-done @ e46364b](https://github.com/cursor/plugins/tree/e46364b8be46000b7df0f260550cd712afbb8d36/cursor-team-kit/skills/what-did-i-get-done) | (c) 2026 Cursor | MIT | [LICENSE-cursor-team-kit](LICENSE-cursor-team-kit) |
| `plugins/dstack/skills/teach/`, `plugins/dstack/skills/principle-model-the-domain/`, `plugins/dstack/skills/create-verification-skill/`, `plugins/dstack/skills/maintain-verification-skill/` (v0.11.3 additions) | [cursor/plugins/pstack @ 3fe2823](https://github.com/cursor/plugins/tree/3fe2823ce17c1656c222d4b7c59d3f82fbf20143/pstack) | (c) 2026 Lauren Tan | MIT | [LICENSE](LICENSE) |
| `plugins/dstack/skills/{swarm,no-comments,technical-writing,bro}/`, `plugins/dstack/agents/comment-sicko.md`, `plugins/dstack/skills/de-mode/playbooks/{babysit,shipping,autopilot-full,autopilot-stack,worktree-cleanup}.md`, `plugins/dstack/skills/de-mode/references/bugbot-triage.md`, `plugins/dstack/skills/de-mode/scripts/`, `plugins/dstack/skills/create-verification-skill/references/feature-map-example/` (v0.14.2 additions) | [cursor/plugins/pstack @ 4612556](https://github.com/cursor/plugins/tree/4612556/pstack) | (c) 2026 Lauren Tan | MIT | [LICENSE](LICENSE) |
| `plugins/dstack/skills/de-mode/playbooks/multi-phase-plan.md` (v0.14.8 addition) | [cursor/plugins/pstack @ 7314f72](https://github.com/cursor/plugins/tree/7314f72/pstack) | (c) 2026 Lauren Tan | MIT | [LICENSE](LICENSE) |
| `plugins/dstack/skills/principle-attack-the-premise/`, `plugins/dstack/skills/principle-test-behavior-not-implementation/` (post-v0.14.8 additions) | [cursor/plugins/pstack @ e8d856f](https://github.com/cursor/plugins/tree/e8d856f/pstack) | (c) 2026 Lauren Tan | MIT | [LICENSE](LICENSE) |
| `plugins/dstack/skills/benchmark-checklist/`, `plugins/dstack/skills/principle-explain-the-number/` (v0.15.6 additions) | [cursor/plugins/pstack @ 23e4138](https://github.com/cursor/plugins/tree/23e4138/pstack) | (c) 2026 Lauren Tan | MIT | [LICENSE](LICENSE) |
| `plugins/dstack/skills/correct/` (v0.15.9 addition) | [cursor/plugins/pstack @ e43c7ee](https://github.com/cursor/plugins/tree/e43c7ee/pstack) | (c) 2026 Lauren Tan | MIT | [LICENSE](LICENSE) |
| `plugins/dstack/skills/poteto-help/` (v0.15.13 addition) | [cursor/plugins/pstack @ 2cbf585](https://github.com/cursor/plugins/tree/2cbf585/pstack) | (c) 2026 Lauren Tan | MIT | [LICENSE](LICENSE) |
| `plugins/dstack/skills/ketchup/` (v0.15.21 addition) | [cursor/plugins/pstack @ 997ffc7](https://github.com/cursor/plugins/tree/997ffc7/pstack) | (c) 2026 Lauren Tan | MIT | [LICENSE](LICENSE) |
| `plugins/dstack/skills/in-your-own-words/`, `plugins/dstack/skills/sharpen/` (v0.15.22 and v0.15.24 additions) | [cursor/plugins/pstack @ 99743e9](https://github.com/cursor/plugins/tree/99743e9/pstack) | (c) 2026 Lauren Tan | MIT | [LICENSE](LICENSE) |
| `plugins/dstack/skills/create-formal-verification-skill/`, `plugins/dstack/skills/maintain-formal-verification-skill/` (v0.15.26 and post-v0.15.27 additions) | [cursor/plugins/pstack @ 7b353f7](https://github.com/cursor/plugins/tree/7b353f7/pstack) | (c) 2026 Lauren Tan | MIT | [LICENSE](LICENSE) |
| `plugins/dstack/skills/statechart/`, `plugins/dstack/skills/ketchup-video/` (v0.15.31 and v0.15.32 additions) | [cursor/plugins/pstack @ e73df47](https://github.com/cursor/plugins/tree/e73df47/pstack) | (c) 2026 Lauren Tan | MIT | [LICENSE](LICENSE) |
| `plugins/dstack/skills/reframe/` (v0.15.48 addition) | [cursor/plugins/pstack @ ca782ed](https://github.com/cursor/plugins/tree/ca782ed/pstack) | (c) 2026 Lauren Tan | MIT | [LICENSE](LICENSE) |

## Components from mattpocock/skills

| Component | Upstream | Change | Copyright | License | License file |
| --- | --- | --- | --- | --- | --- |
| `plugins/dstack/skills/grilling/` | [skills/productivity/grilling @ fe3b143](https://github.com/mattpocock/skills/tree/fe3b143d813e0d9f0b22531e4e4c5f239745d643/skills/productivity/grilling) | None. `SKILL.md` is byte-identical to upstream. The `agents/openai.yaml` file was not imported. | (c) 2026 Matt Pocock | MIT | [LICENSE-mattpocock-skills](LICENSE-mattpocock-skills) |
| `plugins/dstack/skills/data-modeling-docs/` | [skills/engineering/domain-modeling @ fe3b143](https://github.com/mattpocock/skills/tree/fe3b143d813e0d9f0b22531e4e4c5f239745d643/skills/engineering/domain-modeling) | Adapted for data work. `METRICS.md` added beside `GLOSSARY.md`, `docs/adr/` renamed `docs/decisions/` with data-platform examples, contexts drawn per department or domain, and boundary testing with real rows. `GLOSSARY-FORMAT.md` and `DECISION-FORMAT.md` adapt upstream's `GLOSSARY-FORMAT.md` and `ADR-FORMAT.md`. `METRICS-FORMAT.md` is dstack-authored. | (c) 2026 Matt Pocock, modifications (c) 2026 tunotuki | MIT | [LICENSE-mattpocock-skills](LICENSE-mattpocock-skills) |
| `plugins/dstack/skills/definition-grill/SKILL.md` | [skills/engineering/grill-with-docs @ fe3b143](https://github.com/mattpocock/skills/tree/fe3b143d813e0d9f0b22531e4e4c5f239745d643/skills/engineering/grill-with-docs) | Keeps upstream's one instruction, to call `grilling` and the domain-modeling skill (here `data-modeling-docs`). The rest of the body, the comparison procedure, and `references/` are dstack-authored. | (c) 2026 Matt Pocock, modifications (c) 2026 tunotuki | MIT | [LICENSE-mattpocock-skills](LICENSE-mattpocock-skills) |

`plugins/dstack/skills/requirements-grill/` is dstack-authored. It runs its interview by `grilling` and takes the idea of restating the goal first from pstack's `in-your-own-words`.

## What changed in the fork

[CHANGES.md](CHANGES.md) records each dstack release. The history before the fork is in [docs/UPSTREAM-CHANGES.md](docs/UPSTREAM-CHANGES.md).

- Every build for a runtime other than Claude Code was removed (Codex, Pi, OMP, OpenCode, Grok, Antigravity, Muse, GitHub Copilot, MiniMax, Kimi, DeepSeek Harness), together with the installer, the Pi scheduler models, the upstream sync tooling (`tools/sync.mjs`, `tools/upstream.json`, `tools/forks.json`, `tools/substitutions.json`), and their tests.
- The plugin, the marketplace, the plugin directory, and the skill namespace were renamed from `pstack` to `dstack`. Upstream provenance text, URLs, and the changelog were not renamed.
- `hooks/session-start.sh` and `hooks/session-start.ps1` serve Claude Code only. The override sheet is `dstack-models.md` and the opt-out variable is `DSTACK_SESSION_HOOK`.
- `tools/generate.mjs` and `tools/runtimes.mjs` were reduced to the Claude Code build.
- Skill bodies are unchanged from pstack-claude 0.9.162 apart from the rename and the removal of text and links that pointed at deleted runtime mappings.
- The router skill `poteto-mode` was renamed `de-mode`, and the agent `poteto-agent` was renamed `de-agent` (dstack 0.2.0). The tables above list them under their new paths. `de-mode`'s description, its data-engineering non-negotiables, its Autonomy section, and its role lines, the SessionStart routing instruction, and the `models.json` roles were rewritten for data engineering. The rest of `de-mode`, its playbooks, and its scripts are pstack-claude's text.
- Nine data-engineering principle leaves were added (dstack 0.3.0): `principle-rerun-safely`, `principle-contract-the-schema`, `principle-backfill-on-purpose`, `principle-price-the-scan`, `principle-define-once`, `principle-declare-the-grain`, `principle-reconcile-the-count`, `principle-expand-then-contract`, and `principle-state-the-freshness`. They are dstack-authored and follow the form of the pstack principles they specialize (`make-operations-idempotent`, `boundary-discipline`, `type-system-discipline`, `outcome-oriented-execution`, `sequence-verifiable-units`, `explain-the-number`, `model-the-domain`, `foundational-thinking`, `prove-it-works`, `migrate-callers-then-delete-legacy-apis`). `de-mode`'s Principles index gained a Data group for them. `principle-experience-first` was removed.
- `grilling`, `data-modeling-docs`, `definition-grill`, and `requirements-grill` were added (dstack 0.4.0). The table above lists what each takes from mattpocock/skills. `de-mode`'s non-negotiables route a metric definition to `definition-grill` and an underspecified data request to `requirements-grill`.
- `.github/FUNDING.yml` and the Scorecard workflow, which belong to the upstream maintainer, were removed.

## Modifications

Per the MIT license, modifications are permitted. dstack-authored files include `NOTICE.md` (this file), `README.md`, `CHANGES.md`, `Dockerfile`, `.github/workflows/ci.yml`, `plugins/dstack/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, and the rewritten tests under `tests/`. Files that carry pstack-claude's own modifications over pstack, such as `plugins/dstack/skills/babysit/SKILL.md` (independently authored there as the Claude Code analog of Cursor's `/babysit`), stay under that notice.

`LICENSE-cursor-team-kit` and `LICENSE-thermos` are copied verbatim from upstream cursor-team-kit and thermos. `LICENSE-mattpocock-skills` is copied verbatim from mattpocock/skills at `fe3b143`.
