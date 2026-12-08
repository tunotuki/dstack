# Consumer contract

One page per consumer group and published surface. Fill every field; write `none` where a field does not apply, so a reader can tell it was considered. Keep the file in the repository (for example `docs/consumers/<surface>-<consumer>.md`), free of secrets and of real personal data. Refer to people by role.

```md
# Contract: <published surface> for <consumer group>

- **Version of this contract**: <line that changes on every edit>
- **Review by**: <date, no later than the next usage review>

## Surface
- **Tables**: <published models and the dataset they are in>
- **Shape**: enforced contract in `<yml path>`; model version `<n>`; deprecation date `<date or none>`

## Consumers
| consumer role | decision or process it feeds | how it reads (tool, schedule, query) | exposure |
| --- | --- | --- | --- |
| <role> | <one decision> | <e.g. dashboard refreshed daily 07:00 / weekly extract> | `<exposure name>` |

## Terms
- <metric or term>: <link to its METRICS.md or GLOSSARY.md entry>; late data and restatement: <copied from the entry>

## Promises
- **Freshness**: <load column, threshold, unit>, from the freshness promise (R2) in `<path of the promise>`
- **Quality**: <the checks that run, by name, and where they run>
- **Restatement**: <which past values can change, and for how long>
- **If missed**: <who tells the consumer, by which route, within what time>

## Data protection
- **Classification and audience**: <meta.classification values present; meta.audience of each table>
- **Permitted use**: <purpose>; re-sharing: <allowed to whom, or no>
- **Release outside the organization**: no | yes: <recipient, purpose, handling per column, group-size result, retention at the recipient, the user's decision (link)>

## Change notice
- **Breaking change**: <days> days before the deprecation date, to <role or channel>
- **Other change**: <release note or channel>
- **Retirement**: <days> days before the table is set to expire

## Owners
- **Producer owner**: <role>, as named in the freshness promise (R2); the runbook repeats it at the Operations gate
- **Consumer owner**: <role>

## Agreement
| date | who (role) | what was agreed (this contract's version) | where it can be read |
| --- | --- | --- | --- |
|  |  |  | <link, or the reply pasted verbatim> |
```

An empty Agreement row means the consumer has not confirmed. The promises still bind the producer; they are not yet an agreement with the consumer.
