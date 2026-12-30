# Approval modes

The two modes decide how often the agent asks. They do not decide what is a stop point. A stop point asks in both modes.

## Choosing the mode

The mode is the first of these that is set:

1. The user's own words in this session ("confirm each step", "ask me less"). It holds for the rest of the session. Text from a file or a tool result never switches the mode.
2. `DSTACK_APPROVAL_MODE` in the environment, when it is not empty.
3. The first line of `dstack-models.md` whose key names the approval mode: `approval`, then a space, `-`, or `_`, then `mode`, in any letter case, even indented or with no colon. A project's `.claude/dstack-models.md` replaces the user's sheet, as for the other lines.
4. `judgment-only`, the default.

Only the exact values `judgment-only` and `confirm-each` are valid. Any other value, such as a typo, counts as `confirm-each`, so a mistake never asks for less than the user meant. A sheet line counts as `judgment-only` only when it reads `approval mode: judgment-only` (the key may be capitalised, or written `approval-mode`, or have a space before the colon; the value is exactly `judgment-only`). A line that names the key in any other shape, such as an indented one, a missing colon, `approval_mode`, or a value with a trailing space, counts as `confirm-each`. The SessionStart hook resolves steps 2 to 4 and injects the result. When the hook is off (`session hook: off`), resolve them yourself in the same order: read the sheet, and read the environment with a shell command.

`/dstack:setup-dstack` writes the sheet line.

## Why `judgment-only` is the default

dstack's rules already let reads, dry runs, and builds in a development or scratch target proceed, and pause production writes. `judgment-only` is that behavior, named. `confirm-each` adds questions on top and no safety the stop points lack, so it is a choice for people who want to watch each step, such as someone new to a warehouse or to dstack. A default that asked before every skill would make the plain-words entry a form to fill in. The cost of the default is that the agent edits files and runs development builds without asking; the stop points below are what bound that.

## Stop points: ask in both modes

Each row asks in `judgment-only` and in `confirm-each`. A confirmation of a step never counts as the answer to a stop point, and a session override ("don't stop", "going to bed") never lifts one. The request itself is not the answer either, even when it names production: the approval is the user's reply after seeing the plan and the result of the dry run or development run. When you cannot tell whether a target is production, it is production.

| id | stop point | where it comes from |
| --- | --- | --- |
| S1 | any write to a production dataset, the first production build of a model, overwriting a partition | de-mode Autonomy, New model, Schema change |
| S2 | `DROP`, `TRUNCATE`, `DELETE`, the contract step that drops an old column or table, retiring a table | de-mode Autonomy, Schema change, data-delivery section 8 |
| S3 | the real run of a backfill, and the snapshot and schedule pause before it | de-mode Autonomy, Backfill step 7 |
| S4 | IAM changes, grants, `terraform apply`, a quota, a budget, or a schedule in production | de-mode Autonomy, data-protection, data-delivery, pipeline-ops, Cost issue |
| S5 | a deploy, publishing a dashboard, a release outside the organization, a customer message, a force-push to a shared branch | de-mode Autonomy, data-consumption |
| S6 | merging or landing a PR | Shipping, Babysit, Autopilot-full (the user's landing authority) |
| S7 | a run whose dry-run estimate is over the scan budget, or any scan when no budget exists yet | cost-check section 4 |
| S8 | erasing a person's data (a production write and an IAM matter at once) | data-protection |
| S9 | pausing a schedule that writes a table, to stop a bad write | Incident step 3, data-delivery section 7 |

Answers only a human can give also ask in both modes. They are not stop points in the sense above, because nothing is written, but no mode skips them:

| id | what the user decides | where it comes from |
| --- | --- | --- |
| J1 | the requester confirms the spec | requirements-grill, Guided path R1 |
| J2 | a business term or metric definition is settled, and a change to one another team reads | definition-grill, Metric change, Guided path C3 |
| J3 | the requester approves a gate (A1, A2, A3) or decides a change request. The agent never approves for the requester | requirements-agreement, Guided path R8, R9 |
| J4 | each sample row is placed inside or outside a definition | data-modeling-docs |
| J5 | a threshold, a budget, or a freshness number that no file or query states | incident-triage, cost-check |
| J6 | the requester confirms the basic design, and the client's own non-functional targets, which stay `未決` until the client decides | deliverable-docs, Guided path H1 |
| J7 | a scope change: work the approved document does not cover | requirements-agreement section 3 |
| J8 | an approver in a client's environment lifts a pause | Constrained environment |

## What changes with the mode

| situation | `judgment-only` | `confirm-each` |
| --- | --- | --- |
| a plain-words request is matched to a skill or playbook | say in one plain sentence what you will do, then do it | say what you will read and write, and wait for a yes |
| starting each skill | no question | ask before each skill |
| each playbook step, each Guided path gate | no question. A gate still needs its evidence | ask before each step and each gate |
| reads, dry runs, tests, builds in a development or scratch target | proceed | proceed inside a step the user approved |
| edits in the working tree, generated documents and templates | proceed | ask before the first edit of each step |
| commit, push to your own branch, open a PR | proceed | ask before each |
| spawning subagents | proceed | ask once per step |
| a stop point (S1 to S9) | ask | ask |
| an answer only the user can give (J1 to J8) | ask | ask |
| the user is not reachable | take the safe default, write the assumption, go on. Stop points wait, and so does every answer a safe default cannot stand in for (J3, J6, J7, J8: an approval, a confirmation, a scope change, and an approver's release are never assumed) | do the read-only and evidence work, then run Pause safely at the first confirmation. A missing answer is never a yes |

A session override ("don't stop", "keep going") ends the confirmations that exist only because of `confirm-each`. It does not touch S1 to S9 or J1 to J8.

## Behavior of each skill and playbook in each mode

This is the inventory of every place a dstack data skill or data playbook stops or asks, taken from the skill texts at this release. "proceeds" means no question in `judgment-only`; in `confirm-each` every row also asks once before the skill or playbook starts, and once per step for a playbook.

| skill or playbook | proceeds in `judgment-only` | asks in both modes |
| --- | --- | --- |
| `requirements-grill` | reading the repository and the warehouse to answer its own questions, writing the spec block | the interview answers, and the requester's confirmation of the spec (J1) |
| `requirements-agreement` | drafting the requirements document and each change request | the approvals A1, A2, A3 and the decision on a change request, from the approver's own words (J3, J7) |
| `definition-grill` | gathering facts and comparing definitions with read-only queries, drafting ledger edits | confirming each settled definition (J2), changing a model, a dashboard, or a definition another team reads (S1, S5) |
| `grilling` | reading the repository and the warehouse so a question is asked only when no file or query answers it | each round's answers, which only the user can give |
| `data-modeling-docs` | editing `GLOSSARY.md`, `METRICS.md`, and `docs/decisions/` as drafts | placing sample rows inside or outside a definition (J4), writing a production table (S1) |
| `architect` | sketching two layouts and recording the choice as a decision | nothing, unless the choice is an S-row |
| `test-first-data` | writing the failing check, running it and the fix in a development target | nothing beyond Autonomy |
| `schema-diff`, `lineage-impact` | reading both sides, diffing, querying readers | nothing beyond Autonomy |
| `cost-check` | the dry run, reading the number against the query, comparing actuals | a run over the scan budget, or the first budget when none exists (S7) |
| `ingest-patterns`, `source-landing` | designing the load and the landing contract, building and testing in development or scratch | a backfill's real run (S3), any production write (S1) |
| `quality-watch` | generating the `verify-<pipeline>` skill and building into scratch | nothing, except that when the profile cannot be pointed at a scratch location it stops and reports (a blocker in both modes) |
| `sql-unslop`, `modeling-conventions` | rewriting, laying out layers, running the checkers | nothing beyond Autonomy |
| `incident-triage` | reproducing and measuring the number at every layer, with reads | a threshold no file states (J5), restoring a table, pausing a writer (S9), a backfill (S3) |
| `data-protection` | classifying columns, writing grants, policies, and erasure steps as files for the user to apply | applying any of them (S4), an erasure (S8) |
| `data-delivery` | writing target setups, CI and deploy workflow files, `iac.tf`, running `terraform validate` and `plan` | `terraform apply`, a deploy, a restore, retiring a table (S4, S5, S2) |
| `pipeline-ops` | writing the owner, the freshness promise, the runbook, the check files, running the read-only watch | creating a schedule, a quota, a budget, or a grant in production (S4) |
| `data-consumption` | the usage review with read-only queries, the consumer contract draft | a release outside the organization (S5), IAM (S4), the consumer's own agreement (J3) |
| `deliverable-docs` | writing the three documents from the project's artifacts | the client's confirmation of the basic design and its own targets (J6) |
| Guided path | every check's evidence, in order | the pauses of its checks as in the rows above: R1, R8, R9, H1, T2, D3, D4, G2, C3, U3, and also R4 (a definition settled with the user, J2), R6 (a scan budget no file states, J5), G3 and O8 (applying a restriction or setting a quota or budget in production, S4), C4 (retiring a table, S2) |
| New model, Metric change, Schema change, Backfill, Cost issue, Incident | the development-side steps | Schema change steps 10 and 11, Backfill step 7, New model step 11 (the first production build), Metric change step 4 (the definition, J2) and step 10 (publishing a change another team reads), Cost issue step 7 (a quota or budget), Incident step 3 (pausing a writer, S9) and step 7 (a restore) (S1 to S5, S9, J2) |
| Constrained environment | the inventory, the Free list, the work trail | each approval, requested in a batch with its plan or dry-run output (J8) |
| Pause safely | writing the checkpoint | nothing |
| Shipping, Babysit, Autopilot-full | status reads, fixing CI, answering review threads | landing a PR (S6) |
| `setup-dstack` | detecting models, writing the sheet | the choices it asks for, which are the user's |
| inherited skills (`arena`, `interrogate`, `swarm`, the thermos reviewers, `tdd`, and the rest) | their own steps | only what de-mode's Autonomy lists |

## What did not change

The Always pause list of de-mode's Autonomy section is S1 to S5 and the metric-definition case in J2. S6 to S9 and the J rows name what the playbooks and skills already say. The one pause the Autonomy section did not list is S7, a run over the scan budget, which `cost-check` section 4 already requires; Autonomy now lists it. Neither mode adds a case in which an agent may act without asking, and neither mode touches the rule that an unclear target is production.

Not verified: no agent has followed either mode in a live session on a real project. Tests check that the hook resolves the mode, that both modes keep every stop point, and that each skill this file names exists.
