---
name: requirements-agreement
description: "Turn a confirmed spec into a requirements document the requester approves, get each approval on record, and handle a scope change after approval by writing its impact and re-estimate before any work starts. Use when data work is done for a business team or another department, after requirements-grill and before design, when a requester asks for something beyond the approved scope, or for /requirements-agreement."
---

# Requirements agreement

Work done for another team goes wrong in three ways: the requester never agreed to what was built, nobody can show what was agreed, and the scope drifts after the agreement without anyone pricing the drift. This skill closes those three. It starts where **requirements-grill** ends: the spec block is confirmed in conversation, and this skill makes it a document someone can approve, records who approved what, and holds every later change to the same standard.

The agent never approves for the requester. An approval is the approver's own words in a place that outlives the conversation. When no approver can be reached, the gate stays open and the work that depends on it waits; stating an assumption and going on (de-mode's "Before you edit" section) does not pass a gate.

Documents live in the repository so a reviewer can read them with the code: `docs/requirements/<slug>.md` for the requirements document and `docs/changes/NNNN-<slug>.md` for each change request, numbered like the decision records of **data-modeling-docs**. Create the directories when the first file is needed. Keep them free of secrets and of real personal data; refer to a source system by its role, not by a credential or a connection string.

## 1. Write the requirements document

Run **requirements-grill** first and keep its spec block. Then copy [references/requirements-doc.md](references/requirements-doc.md) and fill each section from that block, quoting the settled answer instead of paraphrasing it:

| section | filled from | what makes it approvable |
| --- | --- | --- |
| Purpose | spec Goal | One decision, one named user of the result, how often it is made. |
| Scope | Delivery, Grain and key, Sources, Dimensions and filters | A reader can list the artifacts the requester will receive. |
| Out of scope | the branches the requester deferred, `Open` | Each item is something a reader might reasonably expect and will not get. An empty list means it was not thought about. |
| Metrics and terms | Metrics, glossary | Each name links to its `METRICS.md` or `GLOSSARY.md` entry, or says `pending definition-grill` with who settles it. |
| Freshness and cost promise | Freshness, History, Cost, If wrong or late | A number and a unit for each: deadline, scan budget, schedule, who is told on a miss (**principle-state-the-freshness**, **principle-price-the-scan**). |
| Sensitive data | Sensitive data | Fields and handling, or `none` with the sources read. |
| Acceptance criteria | all of the above | Each is a check the requester can watch pass: a query, its expected rows or totals, and who runs it. |
| Assumptions and open items | `Open` | Each has an owner and a date by which it must be settled. |
| Approvals | section 2 | Empty until someone approves. |

Write each acceptance criterion so it can fail. "The numbers are correct" cannot fail; "the daily total of `<metric>` for a named day equals the figure in `<source report>` to the unit" can. Derive the expected values from the requirement, not from what the build produces (**principle-test-behavior-not-implementation**). A criterion no query or inspection can decide goes back to the requester as a question.

Terms the document uses that mean something different to a different reader are a **definition-grill** session, not a sentence in the document.

## 2. Approval gates

Three points need a named person's approval. Pass each in order; the next does not start until the one before it has evidence.

| gate | approver | what is approved | work that waits |
| --- | --- | --- | --- |
| A1 Requirements | the requester, the person whose decision the result serves | the document of section 1, as a whole | design, and every build step |
| A2 Design | the owner of the data the design reads or changes, and the requester when the design changes what A1 promised | the layout, the grain, and anything hard to reverse, recorded as decisions (**data-modeling-docs**) | the build |
| A3 Acceptance | the requester | that every acceptance criterion passed, each with its run | the hand-over, and any production write (which also waits under de-mode's Autonomy) |

When the requester and the data owner are one person, one approval can serve both gates if the record names both roles. When an approver is a group, name who may speak for it.

**Evidence.** An approval is recorded in the document's Approvals table: the gate, the approver's name or role, the date, what exactly was approved (the document's commit hash or version line), and where the approval can be read (a link to a ticket comment or message, or the approver's reply pasted verbatim). "Approved verbally" is not evidence; ask for the one-line reply and paste it. An approval of a different version than the one now in the repository is not an approval of this one. Edit an approved document only through section 3, so a version line always matches what was approved.

**Withheld or partial approval.** A reply with conditions is recorded as the conditions, not as an approval. `Approve with changes` on a change request is the one exception: the changes are written into the request, the approver confirms the written version, and that confirmation is the approval. Silence is not approval; say when the question was sent and to whom, and keep the gate open. Do not start work on the parts that are agreed unless the requester said that part may start, and record that sentence.

## 3. Change control

After A1, the document is the baseline. A request that changes anything the document says (a metric, a grain, a source, a filter, a freshness or cost number, a reader, an acceptance criterion, or a new artifact) is a change, however small it sounds. A request that only asks for the agreed thing to work as agreed is a defect, not a change; say which it is and why, citing the document line.

Do not edit the model, the SQL, or the document for a change before the change is approved. Open [references/change-request.md](references/change-request.md) as the next `docs/changes/NNNN-<slug>.md` and fill it in this order:

1. **Request.** Who asked, in their words, and the date. Quote it; do not rewrite it.
2. **Baseline.** The document lines it touches, quoted.
3. **Impact.** For each item, a measured fact or an estimate marked as one:
   - Effort: the steps repeated or added, by the playbook that would run them, and the hours or days for each. Name what is not yet known.
   - Schedule: what moves, and the date the agreed delivery now reaches. A change that moves no date says what absorbs it.
   - Existing deliverables: every table, model, test, metric entry, exposure, and runbook line that changes. Find the readers beyond dbt with **lineage-impact** and classify the schema change with **schema-diff**. A metric someone else reads goes through **definition-grill** and waits for the user.
   - Data protection and cost: whether the change adds a sensitive field (**data-protection**) or a scan (**cost-check**), with the dry-run bytes.
   - Acceptance: which criteria change or are added.
4. **Re-estimate.** The new total against the baseline, and each point on which the estimate leans: a source not yet read, a definition not yet settled, a reader not yet found. State the cheapest alternative that meets the request, and what the request costs if it is split or postponed.
5. **Decision.** Approve, approve with changes, defer, or reject, by the approver who holds A1, with the evidence of section 2. A deferred or rejected change stays in the file with its reason.

Only after the decision is approved: raise the document's version line, apply the change to it, record the new A1 approval for that version, and run the playbook for the work. A raised version also voids the A2 approval of the older version: when the change touches the design (a source, the grain, a filter, a dimension), get A2 again for the version the build now follows. A change that leaves the design untouched keeps its A2, and the record says so. A change to something already past A3 is a new request with its own A1.

Several small requests that arrive together are one change request per request unless the requester treats them as one; the count is part of the impact.

## Hand-over

Reply with the path of the document and its version line, the gates passed with the approval evidence of each, the gates still open and who they wait on, and each change request with its decision. Say plainly which work waited and why.
