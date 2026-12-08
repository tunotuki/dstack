// Port-local rules live in files the port has forked, which tools/sync.mjs
// three-way merges: a clean merge is written, and a conflict is written with
// markers for a human to resolve. A rule dropped in either reads as a clean
// sync, so each one is pinned here by the sentence that carries it, with the
// issue or PR that earned it.
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const skillsDir = fileURLToPath(new URL("../plugins/dstack/skills", import.meta.url));

const rules = [
  {
    source: "#71 callable driver policy",
    file: "de-mode/SKILL.md",
    phrase: "fall back to `run` when the repo has none",
  },
  {
    source: "#71 generated skill name",
    file: "create-verification-skill/SKILL.md",
    phrase: "YAML frontmatter (`name: verify`",
  },
  {
    source: "#71 preserve the original generator trigger",
    file: "create-verification-skill/SKILL.md",
    phrase: "make a control skill for this repo",
  },
  {
    source: "#71 maintain older generated skills",
    file: "maintain-verification-skill/SKILL.md",
    phrase: "or `.claude/skills/verify-*/` from an older generator",
  },
  {
    source: "#71 formal skill must not take the driver name",
    file: "create-formal-verification-skill/SKILL.md",
    phrase: "never `verify` or a `verify-` prefix, which belong to the driver skill `/create-verification-skill` writes",
  },
  {
    source: "#71 formal maintainer skips the driver skill",
    file: "maintain-formal-verification-skill/SKILL.md",
    phrase: "The project `verify` skill that `/create-verification-skill` writes drives the app and is not one.",
  },
  {
    source: "#72 task fallback keeps skipped steps",
    file: "de-mode/SKILL.md",
    phrase: "with the playbook steps verbatim and each `skip: <reason>` line",
  },
  {
    source: "#72 task fallback is a local checklist",
    file: "de-mode/SKILL.md",
    phrase: "an uncommitted `todo.md` Markdown checklist",
  },
  {
    source: "#229 parallel sessions keep separate todolists",
    file: "de-mode/SKILL.md",
    phrase: "When several sessions share the checkout, name it `.audit/<task-slug>.todo.md`",
  },
  {
    source: "#387 desktop app plan tool is named",
    file: "de-mode/SKILL.md",
    phrase: "In the Claude desktop app, `mcp__ccd_turn__update_plan` asks for items of about seven words.",
  },
  {
    source: "#387 desktop app keeps the verbatim checklist",
    file: "de-mode/SKILL.md",
    phrase: "keep this checklist as well, with the playbook steps verbatim and each `skip: <reason>` line",
  },
  {
    source: "#58 stop before you re-delegate",
    file: "de-mode/SKILL.md",
    phrase: "Stop the abandoned agent first, and confirm it stopped.",
  },
  {
    source: "#58 delegate isolation",
    file: "de-mode/playbooks/feature.md",
    phrase: "Give every file-writing delegate its own worktree",
  },
  {
    source: "#228 delegate worktree starts from the branch",
    file: "de-mode/playbooks/feature.md",
    phrase: "create its worktree with `git worktree add <path> -b <delegate-branch> HEAD`",
  },
  {
    source: "#59 item 1 drain the roster",
    file: "de-mode/playbooks/opening-a-pr.md",
    phrase: "stop every one that holds it, including grandchildren you never launched",
  },
  {
    source: "#59 item 2 verify the process",
    file: "principle-prove-it-works/SKILL.md",
    phrase: "Verify the process as well as the outcome.",
  },
  {
    source: "#59 item 3 red is a colour",
    file: "principle-prove-it-works/SKILL.md",
    phrase: "Red is a colour, not a measurement.",
  },
  {
    source: "#59 item 3 quote the failure content",
    file: "tdd/SKILL.md",
    phrase: "Quote the failure content",
  },
  {
    source: "#59 item 4 search the places the rules name",
    file: "recall/SKILL.md",
    phrase: "A search that skips a place the project's rules name is not exhausted.",
  },
  {
    source: "#59 item 5 blast-radius before design",
    file: "blast-radius/SKILL.md",
    phrase: "a brief that asserts something about existing code",
  },
  {
    source: "#59 item 6 load the platform skill",
    file: "de-mode/SKILL.md",
    phrase: "load that platform's skill",
  },
  {
    source: "#59 item 7 severity picks the artifact",
    file: "de-mode/SKILL.md",
    phrase: "severity decides its artifact, not where it turned up",
  },
  {
    source: "#86 confirm the first status read",
    file: "de-mode/playbooks/babysit.md",
    phrase: "confirm that the PR or stack it reports matches the request",
  },
  {
    source: "autopilot verify loop: only findings the diff causes go back",
    file: "de-mode/playbooks/autopilot-full.md",
    phrase: "A problem the PR's base already has, whether trunk or the PR below it in a stack, doesn't block unless the PR copies it or newly reaches it.",
  },
  {
    source: "autopilot verify loop: bounded rounds",
    file: "de-mode/playbooks/autopilot-full.md",
    phrase: "Two fix-forwards per PR is the ceiling.",
  },
  {
    source: "autopilot verify loop: size stated before fan-out",
    file: "de-mode/playbooks/autopilot-full.md",
    phrase: "A program of more than three owners waits for the operator's go on that size",
  },
  {
    source: "#188 no self-review in place of an independent one",
    file: "de-mode/SKILL.md",
    phrase: "Never count your own review, passing tests, or CI as the independent verdict.",
  },
  {
    source: "#188 a missing reviewer blocks the gate",
    file: "de-mode/SKILL.md",
    phrase: "Record `BLOCKED: independent review` in the todolist",
  },
  {
    source: "backnotprop/pstack#14 an outside rule nobody can check is held, not deleted",
    file: "de-mode/references/agents/comment-sicko.md",
    phrase: "the comment stays put as a `HOLD`, the one case where doubt is not meat",
  },
  {
    source: "backnotprop/pstack#14 a kill of an outside rule cites its evidence",
    file: "de-mode/references/agents/comment-sicko.md",
    phrase: "dies, and the kill cites the page or file",
  },
  {
    source: "backnotprop/pstack#14 the parent keeps each HOLD",
    file: "no-comments/SKILL.md",
    phrase: "and where to check it is not an ambiguous keep. Leave it in place and report it open.",
  },
  {
    source: "backnotprop/pstack#14 a second rejection keeps the accepted findings",
    file: "no-comments/SKILL.md",
    phrase: "fail `/no-comments` for that report's rejected findings, not for the run.",
  },
  {
    source: "backnotprop/pstack#14 an outside-rule kill needs a refuting citation",
    file: "no-comments/SKILL.md",
    phrase: "unless the report cites a documentation page or source file that refutes the rule",
  },
  {
    source: "dstack#3 DE autonomy pauses on a real backfill",
    file: "de-mode/SKILL.md",
    phrase: "the real run of a backfill (its dry run and a sample range in development proceed)",
  },
  {
    source: "dstack#3 DE autonomy treats an unknown target as production",
    file: "de-mode/SKILL.md",
    phrase: "When you cannot tell whether a target is production, treat it as production.",
  },
  {
    source: "dstack#3 conflicting metric definitions are settled by rows",
    file: "de-mode/SKILL.md",
    phrase: "run both and report which rows differ and by how much",
  },
  {
    source: "dstack#3 a data change is done when the numbers reconcile",
    file: "de-mode/SKILL.md",
    phrase: "A green build is not that evidence.",
  },
  {
    source: "dstack#9 a definition conflict is settled by rows",
    file: "definition-grill/SKILL.md",
    phrase: "A conflict is settled by rows, never by preference.",
  },
  {
    source: "dstack#9 every class of difference gets a cause",
    file: "definition-grill/SKILL.md",
    phrase: "A class you cannot attribute is an open fact, not a question for the user.",
  },
  {
    source: "dstack#9 the comparison checks keys before joining",
    file: "definition-grill/references/compare-definitions.md",
    phrase: "A duplicate key would fan out the comparison join and invent differences.",
  },
  {
    source: "dstack#9 the glossary holds no formulas",
    file: "data-modeling-docs/SKILL.md",
    phrase: "they do not belong in `GLOSSARY.md`",
  },
  {
    source: "dstack#9 requirements-grill does not own the ledgers",
    file: "requirements-grill/SKILL.md",
    phrase: "This skill does not edit `GLOSSARY.md` or `METRICS.md`.",
  },
  {
    source: "dstack#68 the agent never approves for the requester",
    file: "requirements-agreement/SKILL.md",
    phrase: "The agent never approves for the requester.",
  },
  {
    source: "dstack#68 an acceptance criterion must be able to fail",
    file: "requirements-agreement/SKILL.md",
    phrase: 'Write each acceptance criterion so it can fail.',
  },
  {
    source: "dstack#68 no work on a change before its approval",
    file: "requirements-agreement/SKILL.md",
    phrase: "Do not edit the model, the SQL, or the document for a change before the change is approved.",
  },
  {
    source: "dstack#68 de-mode routes agreed scope and its changes to requirements-agreement",
    file: "de-mode/SKILL.md",
    phrase: "→ **requirements-agreement**: the requirements document is approved before design",
  },
  {
    source: "dstack#77 a served metric is read from its implementing model, not recomputed",
    file: "data-consumption/SKILL.md",
    phrase: "Serving it means a reader gets that model's column, not a new calculation of it.",
  },
  {
    source: "dstack#77 an unused table is a candidate, not a verdict",
    file: "data-consumption/SKILL.md",
    phrase: "a candidate for retirement, not a verdict",
  },
  {
    source: "dstack#77 the agent does not release data outside the organization",
    file: "data-consumption/SKILL.md",
    phrase: "The agent writes these down and stops; it does not release.",
  },
  {
    source: "dstack#77 de-mode routes consumer-facing work to data-consumption",
    file: "de-mode/SKILL.md",
    phrase: "→ **data-consumption**",
  },
  {
    source: "dstack#9 de-mode routes a metric definition to definition-grill",
    file: "de-mode/SKILL.md",
    phrase: "Settle the definition with the user through **definition-grill**",
  },
  {
    source: "dstack#11 the failing check runs before the fix",
    file: "test-first-data/SKILL.md",
    phrase: "Confirm it fails for the reason you predicted. Quote the failure content, not the status line.",
  },
  {
    source: "dstack#11 a uniqueness test does not prove the sums",
    file: "test-first-data/SKILL.md",
    phrase: "A uniqueness test passes on a table whose sums are wrong.",
  },
  {
    source: "dstack#11 dbt's breaking-change check is a warning by default",
    file: "schema-diff/SKILL.md",
    phrase: "Without the option the check never fails CI.",
  },
  {
    source: "dstack#11 lineage safety is proven by a query",
    file: "lineage-impact/SKILL.md",
    phrase: "Every row outside `same` must be a row you predicted. A row you did not predict is the finding.",
  },
  {
    source: "dstack#11 INFORMATION_SCHEMA.JOBS is scoped to one project",
    file: "lineage-impact/SKILL.md",
    phrase: "but only for jobs run in the project you query it in, in one region",
  },
  {
    source: "dstack#11 a missing byte count is not a match",
    file: "cost-check/SKILL.md",
    phrase: "do not count the label as matching",
  },
  {
    source: "dstack#11 cost-check embeds no prices",
    file: "cost-check/SKILL.md",
    phrase: "this skill does not convert bytes to money",
  },
  {
    source: "dstack#11 de-mode routes a logic change to test-first-data",
    file: "de-mode/SKILL.md",
    phrase: "A wrong number in a model, or a change to a model's logic → **test-first-data**.",
  },
  {
    source: "dstack#54 de-mode routes personal data and data leaving the company to data-protection",
    file: "de-mode/SKILL.md",
    phrase: "→ **data-protection** before the SQL: classify every column",
  },
  {
    source: "dstack#73 de-mode routes a client-controlled environment to Constrained environment",
    file: "de-mode/SKILL.md",
    phrase: "→ **Constrained environment** playbook before the first edit. A limit is never a reason to skip a check",
  },
  {
    source: "dstack#73 Constrained environment replaces a check it cannot run and never drops it",
    file: "de-mode/playbooks/constrained-environment.md",
    phrase: "Replace a check you cannot run with one that you can. Never drop it.",
  },
  {
    source: "dstack#13 a failing check is a finding, not a reason to loosen it",
    file: "quality-watch/SKILL.md",
    phrase: "Never raise a tolerance, add a filter, or delete a check to make the run pass.",
  },
  {
    source: "dstack#13 reconcile against the layer below, not only the neighbour",
    file: "quality-watch/SKILL.md",
    phrase: "a reconciliation between two wrong tables passes",
  },
  {
    source: "dstack#13 the generated skill owns its target",
    file: "quality-watch/SKILL.md",
    phrase: "Do not generate a skill that writes to a location the run does not own.",
  },
  {
    source: "dstack#13 the generated skill is run before it is handed over",
    file: "quality-watch/SKILL.md",
    phrase: "After Cleanup, confirm the evidence still exists at the named location.",
  },
  {
    source: "dstack#13 a live run named a skill verify-dbt_events, which is not a valid skill name",
    file: "quality-watch/SKILL.md",
    phrase: "the dbt project `dbt_events` gets `verify-dbt-events`",
  },
  {
    source: "dstack#13 sql-unslop rule numbers are stable",
    file: "sql-unslop/SKILL.md",
    phrase: "Rule numbers are stable ids that other skills and reviews cite.",
  },
  {
    source: "dstack#13 a rewrite that changes the result is not unslop",
    file: "sql-unslop/SKILL.md",
    phrase: "A changed result is a behavior change, not a cleanup.",
  },
  {
    source: "dstack#13 incident-triage does not fix",
    file: "incident-triage/SKILL.md",
    phrase: "This skill finds and attributes. It does not fix.",
  },
  {
    source: "dstack#13 a definition difference goes back to definition-grill",
    file: "incident-triage/SKILL.md",
    phrase: "Nothing in the pipeline changes until the definition is settled.",
  },
  {
    source: "dstack#13 de-mode routes an unknown data incident to incident-triage",
    file: "de-mode/SKILL.md",
    phrase: "**incident-triage** finds the first layer where it goes wrong before anyone changes SQL",
  },
  {
    source: "dstack#13 de-mode sends SQL diffs to the proving reviewer",
    file: "de-mode/SKILL.md",
    phrase: "spawn `dstack:sql-reviewer` on the `judgment and prose` model",
  },
];

describe("port-local skill rules", () => {
  test("every pinned phrase is distinctive enough to pin a rule", () => {
    const phrases = rules.map((r) => r.phrase);
    expect(new Set(phrases).size).toBe(phrases.length);
    for (const phrase of phrases) expect(phrase.length).toBeGreaterThanOrEqual(20);
  });

  for (const { source, file, phrase } of rules) {
    test(`${file} keeps the rule from ${source}`, () => {
      expect(readFileSync(join(skillsDir, file), "utf8")).toContain(phrase);
    });
  }
});
