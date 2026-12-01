# Conflicting revenue fixture

Synthetic data for the definition-grill comparison. One `orders` table and two models that both call their output revenue. Finance counts invoiced money net of refunds on the invoice date and drops test orders. Sales counts the gross value of every order not cancelled, on the order date. `GLOSSARY.md` and `METRICS.md` record the finance definition, so the sales model disagrees with the ledger.

Each order exercises one case that moves a revenue number:

| order | case | finance | sales |
| --- | --- | --- | --- |
| o01 | plain order | 1000 on 2026-01-05 | 1000 on 2026-01-05 |
| o02 | invoiced two days after the order | 2000 on 2026-01-08 | 2000 on 2026-01-06 |
| o03 | fully refunded | 0 on 2026-01-07 | 1500 on 2026-01-07 |
| o04 | partly refunded | 2500 on 2026-01-07 | 3000 on 2026-01-07 |
| o05 | not invoiced yet | none | 700 on 2026-01-08 |
| o06 | cancelled before invoicing | none | none |
| o07 | test order | none | 400 on 2026-01-09 |
| o08 | ordered in December, invoiced in January | 1200 on 2026-01-02 | 1200 on 2025-12-31 |
| o09 | plain order | 800 on 2026-01-10 | 800 on 2026-01-10 |
| o10 | cancelled after invoicing, no credit note yet | 600 on 2026-01-09 | none |

`lowered/` holds each model rewritten to one row per order, as the comparison reference asks. The test in `tests/definition-grill.test.mjs` loads `seed.sql` into SQLite, runs the shipped `check-keys.sql` and `compare-definitions.sql` on the two lowered definitions, and checks every class.
