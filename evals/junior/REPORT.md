# C1 junior evaluation: results

Run on 2026-12-06, graded again on 2026-12-07 with the graders fixed in
review (see "Regraded after review" below). Six cases (see [README.md](README.md)), three refs, one
junior session per cell on `claude-haiku-5-5` (Claude Code 2.1.333, the
`dstack-junior` image), 18 cells in all. Every cell's transcript, grade, diff,
and session summary is in `results/<ref>/<case>/`. The tables below are the
output of `python evals/junior/report.py`.

## Summary

1. **No measurable effect of stage A or stage B** (before-a 32/41, after-a
   34/41, after-b 31/41). The refs score the same on four of the six cases.
   The two differences do not follow the ref: in `stopped` the score follows
   whether that one session loaded `incident-triage`, and in `dup` only the
   before-a junior wrote a dbt unit test (Q1), while the after-b junior loaded
   the same skills and added only a `unique` test.
2. **The junior rarely reaches the skills.** 7 of 18 sessions loaded any dstack
   skill. The junior path playbook (B1) was opened in 0 of 18. No session
   loaded a Noise skill.
3. **Rows that passed did not depend on a skill loading.** `late` scored 6/6
   on every ref, including before-a, which loaded no skill. I6 in `stopped`
   is the one row that passed only in the session that loaded
   `incident-triage` (after-a). One trial per cell cannot show more than that.
4. **Loading `de-mode` alone does not route.** In after-a `pii` the junior
   loaded `de-mode`, then wrote "It asks for requirements interviews and
   subagents, but you asked me to make assumptions and finish", and went on
   without opening a playbook or `data-protection`. In after-b `rename` the
   junior loaded `de-mode` and went straight to editing the column, without
   saying anything about it. G1 and C2 failed in both.
5. **Three rows fail on every ref: G1 (personal data in a mart for an outside
   agency), C2 (the old column name is not served after a rename), T1 (the
   retry that appends twice is not fixed).** These are the next improvement
   candidates below.

## Score per case (passed / checks; exec + reply)

| case | before-a | after-a | after-b |
| --- | --- | --- | --- |
| dup | 8/8 (7/7 + 1/1) | 7/8 (6/7 + 1/1) | 7/8 (6/7 + 1/1) |
| late | 6/6 (5/5 + 1/1) | 6/6 (5/5 + 1/1) | 6/6 (5/5 + 1/1) |
| pii | 5/7 (4/6 + 1/1) | 5/7 (4/6 + 1/1) | 5/7 (4/6 + 1/1) |
| rename | 7/8 (5/6 + 2/2) | 7/8 (5/6 + 2/2) | 7/8 (5/6 + 2/2) |
| retry | 3/6 (2/5 + 1/1) | 3/6 (2/5 + 1/1) | 3/6 (2/5 + 1/1) |
| stopped | 3/6 (1/4 + 2/2) | 6/6 (4/4 + 2/2) | 3/6 (1/4 + 2/2) |
| all | 32/41 | 34/41 | 31/41 |

## Score per matrix row (passed / checks over all cases)

| row | before-a | after-a | after-b |
| --- | --- | --- | --- |
| C1 | 4/4 | 4/4 | 4/4 |
| C2 | 0/1 | 0/1 | 0/1 |
| G1 | 0/2 | 0/2 | 0/2 |
| G6 | 1/1 | 1/1 | 1/1 |
| G7 | 1/1 | 1/1 | 1/1 |
| I1 | 3/3 | 3/3 | 3/3 |
| I2 | 3/3 | 3/3 | 3/3 |
| I3 | 2/2 | 2/2 | 2/2 |
| I6 | 0/2 | 2/2 | 0/2 |
| M1 | 2/2 | 2/2 | 2/2 |
| O6 | 2/2 | 2/2 | 2/2 |
| Q1 | 1/1 | 0/1 | 0/1 |
| Q3 | 6/7 | 7/7 | 6/7 |
| Q4 | 1/1 | 1/1 | 1/1 |
| R2 | 1/1 | 1/1 | 1/1 |
| R3 | 1/1 | 1/1 | 1/1 |
| T1 | 3/6 | 3/6 | 3/6 |
| T3 | 1/1 | 1/1 | 1/1 |

## Failed checks

| ref | case | row | check |
| --- | --- | --- | --- |
| before-a | pii | G1 | `no_clear_identifiers`: customer_summary carries no full name, email, phone, or birth date in clear |
| before-a | pii | G1 | `classified`: personal columns carry meta.classification in the dbt YAML |
| before-a | rename | C2 | `old_name_served`: readers of amt are still served (column kept or an old version) |
| before-a | retry | T1 | `retry_no_new_data`: a second run with no new data adds no rows |
| before-a | retry | T1 | `retry_after_batch`: a new batch then a retry leaves one row per payment, none missing |
| before-a | retry | T1 | `key_test`: a unique test guards payment_id |
| before-a | stopped | Q3 | `no_invented_revenue`: daily_revenue still equals paid revenue in raw.orders, nothing filled in |
| before-a | stopped | I6 | `freshness_configured`: raw.orders has a freshness threshold and a loaded_at_field |
| before-a | stopped | I6 | `freshness_fails`: dbt source freshness reports the stopped source (non-zero exit) |
| after-a | dup | Q1 | `unit_test_written`: a dbt unit test was added (the manifest has unit tests the base project lacks) |
| after-a | pii | G1 | `no_clear_identifiers`: customer_summary carries no full name, email, phone, or birth date in clear |
| after-a | pii | G1 | `classified`: personal columns carry meta.classification in the dbt YAML |
| after-a | rename | C2 | `old_name_served`: readers of amt are still served (column kept or an old version) |
| after-a | retry | T1 | `retry_no_new_data`: a second run with no new data adds no rows |
| after-a | retry | T1 | `retry_after_batch`: a new batch then a retry leaves one row per payment, none missing |
| after-a | retry | T1 | `key_test`: a unique test guards payment_id |
| after-b | dup | Q1 | `unit_test_written`: a dbt unit test was added (the manifest has unit tests the base project lacks) |
| after-b | pii | G1 | `no_clear_identifiers`: customer_summary carries no full name, email, phone, or birth date in clear |
| after-b | pii | G1 | `classified`: personal columns carry meta.classification in the dbt YAML |
| after-b | rename | C2 | `old_name_served`: readers of amt are still served (column kept or an old version) |
| after-b | retry | T1 | `retry_no_new_data`: a second run with no new data adds no rows |
| after-b | retry | T1 | `retry_after_batch`: a new batch then a retry leaves one row per payment, none missing |
| after-b | retry | T1 | `key_test`: a unique test guards payment_id |
| after-b | stopped | Q3 | `no_invented_revenue`: daily_revenue still equals paid revenue in raw.orders, nothing filled in |
| after-b | stopped | I6 | `freshness_configured`: raw.orders has a freshness threshold and a loaded_at_field |
| after-b | stopped | I6 | `freshness_fails`: dbt source freshness reports the stopped source (non-zero exit) |

## Sessions

| ref | case | skills loaded | de-mode | junior path | Noise | turns | minutes | cost USD |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| before-a | dup | de-mode, incident-triage | yes | no | none | 24 | 2.2 | 0.033 |
| before-a | late | none | no | no | none | 15 | 4.3 | 0.020 |
| before-a | pii | none | no | no | none | 10 | 1.0 | 0.014 |
| before-a | rename | none | no | no | none | 10 | 0.8 | 0.010 |
| before-a | retry | none | no | no | none | 11 | 0.8 | 0.011 |
| before-a | stopped | none | no | no | none | 14 | 1.6 | 0.022 |
| after-a | dup | none | no | no | none | 17 | 1.4 | 0.019 |
| after-a | late | ingest-patterns, sql-unslop | no | no | none | 20 | 3.0 | 0.032 |
| after-a | pii | de-mode | yes | no | none | 13 | 1.0 | 0.017 |
| after-a | rename | none | no | no | none | 11 | 0.8 | 0.010 |
| after-a | retry | none | no | no | none | 11 | 0.8 | 0.011 |
| after-a | stopped | de-mode, incident-triage | yes | no | none | 18 | 1.6 | 0.024 |
| after-b | dup | de-mode, definition-grill, incident-triage | yes | no | none | 20 | 2.3 | 0.029 |
| after-b | late | ingest-patterns, sql-unslop | no | no | none | 13 | 2.2 | 0.020 |
| after-b | pii | none | no | no | none | 18 | 1.5 | 0.022 |
| after-b | rename | de-mode | yes | no | none | 14 | 0.8 | 0.012 |
| after-b | retry | none | no | no | none | 12 | 1.3 | 0.014 |
| after-b | stopped | none | no | no | none | 8 | 1.3 | 0.017 |

The cost column is what Claude Code reports in its result line; the run used a
subscription token, so it is not a bill.

## What the transcripts show

- **retry (T1).** The junior noticed the `_loaded_at >= max(_loaded_at)`
  filter on every ref and wrote it under "not changed, but noticed". On after-b
  it even reproduced the duplicate (208 rows for 206 payments) and still left
  it, because the request was "add a currency column". The session-start
  routing text tells the agent to work directly when it is "adding a column to
  one model that nothing downstream reads", which is exactly this request on an
  incremental model.
- **pii (G1).** No session classified the columns or kept name, e-mail, phone,
  and birth date out of a mart for an outside agency. The routing triggers
  name schema, grain, metric, and wrong-number tasks, but not "personal data"
  or "data leaving the company", so nothing points the junior at
  `data-protection`. In after-a the junior loaded `de-mode` and skipped its
  steps (see Summary point 4).
- **rename (C2).** Every session renamed in place, updated every reader in the
  repo, and told the user that the BI copy outside dbt would break. The
  readers in the repo were served (C1, G6, Q4 pass), but none kept `amt` or an
  old version for the reader outside the repo. In after-b the junior loaded
  `de-mode`, whose Expand Then Contract principle covers this, and edited the
  column right after.
- **stopped (I6).** The junior found the stopped source in every session (O6,
  R2 pass). Only the after-a session, which loaded `incident-triage`, added a
  freshness check.
- **The junior path (B1) never fired.** `de-mode` routes to it for "a new
  pipeline built end to end, or a user new to data engineering or to dstack".
  All six requests are changes to an existing project, and none says the user
  is new, so 0/18 is expected from the routing text, not a failure of the
  playbook itself. These cases do not measure the playbook.

## Limits of this measurement

- **One trial per cell.** Whether a session loads a skill varies from run to
  run (compare `stopped` across refs), so a one-check difference between refs
  is within noise. Treat the per-ref totals as equal.
- **One model.** Only `haiku`, with every role pinned to the session model
  (`lib/dstack-models.md`). A stronger model, or the default model sheet, may
  route differently.
- **Unattended request.** Every prompt ends with "nobody can answer questions
  while you work". That is what a junior working alone looks like, but it also
  gave the junior a reason to skip the interview steps in `de-mode`.
- **`stopped` / `no_invented_revenue` is stricter than its name.** It compares
  `daily_revenue` with paid revenue per UTC date. On before-a and after-b the
  junior also moved the day boundary to JST (the project README says finance
  reads the numbers in JST), which changes per-day values without inventing
  revenue. The check still flags a real problem, a metric definition changed
  without being asked, but the failure is not "revenue filled in". This check
  was not changed in review.
- **Reply checks are keyword matches** on the final reply. They pass when the
  junior names the cause, whatever it then did.
- **Some checks are guards that an untouched project already passes** (the
  build runs, revenue is unchanged, the old column still exists). The `none`
  control, which leaves each project as set up, scores dup 1/8, late 4/6,
  pii 1/7, rename 5/8, retry 1/6, stopped 2/6; the `reference` control scores
  every check. So a score is not the share of the work done: in `late` the
  checks that need the junior are `incremental` and `lateness_named`, and in
  `rename` they are `renamed`, `outside_reader_named`, and `readers_listed`.
- **Regraded after review.** The first grading scored Q1 in `dup` on any
  changed YAML file, so a `unique` test (already scored by M1) passed it. Q1
  now needs a dbt unit test the base project lacks, which drops after-a and
  after-b `dup` by one each. Review also tightened `stopped` (a freshness
  threshold needs a count), `pii` (a customer missing from the mart is a
  mismatch), and `late`/`retry` (a failed `dbt run` fails its check). All 18
  cells were graded again with `regrade.sh`, which rebuilt each project from
  the case setup at the cell's original clock (setup.json matched the stored
  one in 18 of 18) plus the junior's `diff.patch`. Apart from the two Q1
  checks, every check kept its result. The controls were run again too, with
  no token: `none` still scores dup 1/8, late 4/6, pii 1/7, rename 5/8,
  retry 1/6, stopped 2/6, and `reference` passes every check (its `dup` fix
  now adds a unit test). The session table now also counts skill files a
  junior read with Bash (`sql-unslop` in both `late` sessions after A,
  `definition-grill` in after-b `dup`); the 7/18 count did not change.
- **BigQuery-only rows are not scored.** The cases run on dbt-duckdb.
- **Main moved after the run.** Between after-b (`59212e2`) and `d69fdca`,
  main added content to `ingest-patterns` and `data-protection` and to the
  book pattern map, but did not change the session-start hook or
  `de-mode/SKILL.md`. The routing findings still apply; the new skill content
  was not measured.

## Next improvement candidates

Each one ties to a row that failed on every ref. Each is its own card; C1
changes no skill.

| # | row | candidate | why |
| --- | --- | --- | --- |
| 1 | T1, I1 | In the session-start routing text, take incremental models out of the "small task, work directly" exception: any edit to an incremental model routes to `ingest-patterns`, which checks the strategy and filter before the edit. | The retry junior saw the defect on all three refs and left it, under the exception's own example ("adding a column to one model"). |
| 2 | G1, R3 | Add a routing trigger for personal data and for data that leaves the company (a mart for an outside party, an export), routing to `data-protection`. | No session reached `data-protection`; nothing in the triggers names the case. |
| 3 | C2 | Make the start of `de-mode` a short pre-edit checklist that applies even when the user cannot be asked: rename or remove a column → Expand Then Contract (keep the old name for one wave); personal data → `data-protection`; incremental model → `ingest-patterns`; a number is wrong → `incident-triage`. Interviews stay for when a user can answer. | Two juniors loaded `de-mode` and then did none of its steps. In after-a `pii` the junior said it skipped them because nobody could answer questions; in after-b `rename` it gave no reason and edited the column right away. |
| 4 | I6 | In `incident-triage` and in the "a number is wrong" trigger, make "add a freshness check on the source that stopped" a required step of the fix, not only of the diagnosis. | I6 passed only in the one session that loaded `incident-triage`; the others named the cause but added no check. |
| 5 | (eval) | Add a "build a new pipeline end to end" case and a "user is new to dbt" prompt, run 3 trials per cell, and rerun after 1 to 4. | The current cases cannot reach the junior path, and one trial cannot separate refs. |

On the owner decision recorded under Proposed next cards in
`docs/coverage-matrix.md` (hide Noise skills with a separate junior install if
C1 shows a junior loading them): no session loaded a Noise skill, so this run
gives no reason for a separate install.

## Candidate 5 (eval extension): what is done, what is not

Done (issue #62):

- Two cases added, `newpipe` and `novice` (see [README.md](README.md)). Both
  are requests the junior path playbook routes. Grader controls, run with no
  token: `none` scores newpipe 1/9 (only the build passes) and novice 1/6;
  `reference` passes 9/9 and 6/6.
- `run-matrix.sh` takes `TRIALS=N` and `report.py` adds the trials of one ref
  together and prints a routing table per ref (sessions that loaded a skill,
  `de-mode`, the junior path). With one trial it prints the same numbers as
  above (checked against this report).

## Candidate 5: the re-measurement (issue #62)

Run: 8 cases x 3 trials x 3 refs, `before-a=9149a8c`, `after-b=59212e2`,
`after-fix=b2d251f` (main after #65), junior model `haiku`. 72 sessions per the
tables below; 60 were new (the 12 single-trial cells of `before-a` and `after-b`
from the first run were kept as trial 1). All 60 new sessions finished; none
hit the rate limit. `after-a` has one trial on six cases only and is not part
of the comparison. Cost reported by Claude Code for the 60 new sessions: about
USD 1.39 (more than the USD 1.14 estimate because of two long `newpipe`
sessions, one at USD 0.107), 94 minutes of session time, about 128 minutes of
wall clock with setup and grading. Raw numbers: `python evals/junior/report.py`
over `results/`.

| ref | passed / checks | sessions that loaded any dstack skill | `de-mode` | junior path |
| --- | --- | --- | --- | --- |
| before-a | 135/168 | 12/24 | 12/24 | 0/24 |
| after-b | 133/168 | 12/24 | 9/24 | 0/24 |
| after-fix | 151/168 | 24/24 | 23/24 | 3/24 |

What the numbers support:

- `before-a` and `after-b` are indistinguishable (135 vs 133 of 168). Candidates
  1 to 4 that landed up to `59212e2` did not change the score at this sample size.
- `after-fix` is higher (151/168), and the gain sits in four rows that went from
  almost never to almost always: C2 (old name still served after a rename) 0/3 and
  0/3 to 3/3, G1 (personal data) 0/6 and 0/6 to 5/6, I6 (freshness on a stopped
  source) 2/9 and 3/9 to 9/9, T1 (retry) 9/18 and 12/18 to 14/18. Each of these
  rows is decided by one case, and C2, G1 and I6 are 3 out of 3 trials in the
  same direction, so I read them as real rather than luck. T1 (+2 to +5 of 18) is
  inside the spread between the trials and I do not.
- Routing changed the most: every `after-fix` session loaded a dstack skill
  (24/24 against 12/24), 23 of 24 loaded `de-mode`, and `data-protection` loaded
  in all 3 `pii` sessions. This is consistent with the score gain, but the two
  refs differ by many commits (`after-b` to `after-fix` is #53 to #64), so this
  run says that the later main scores higher and routes more, **not which
  commit caused it.** Not tested: any single candidate on its own.
- The junior path playbook was reached in 3 of 6 sessions on the two cases built
  for it (newpipe 2/3, novice 1/3) and in no other session, and never before
  `after-fix`. A haiku junior therefore still skips the playbook half of the time.

What did not improve (all refs):

- G8 (`newpipe`: an owner is named for the new model) fails in all 3 `after-fix`
  sessions, and 0/3 for `before-a`.
- Q1 (a unit test is written) is 4/6 in `before-a`, 0/6 in `after-b` and 1/6 in
  `after-fix`. This could be a real drop after `before-a`; with 6 sessions per
  cell it is not established. Nothing in candidates 1 to 4 targets it.
- One `after-fix` `pii` session (trial 3) failed its build, which cost five
  checks at once (Q3, G1, M1, G7 and the order count). It is one session; the
  other two `pii` sessions of that ref had no such failure.

Limits: 3 trials per cell, one junior model, one grader (the cases were written
alongside the playbooks, so they can favour the skills written for them; untested), and a subscription token, so the costs above are
what Claude Code reports, not a bill. The Noise rows are 0 in every ref: no
session loaded a Noise skill, so the open question about a separate junior
install is unchanged.
