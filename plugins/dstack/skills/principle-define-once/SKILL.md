---
name: principle-define-once
description: "Apply when a metric, a business rule, or a filter is about to be written in a second place. One definition, one implementing model, one owner."
user-invocable: false
---

# Define Once

A metric has one definition and one model that implements it. Every dashboard, extract, and downstream model reads that model. Do not re-derive it in a query, a BI calculation, or a copy of the SQL.

Before writing a number's logic, search for an existing definition in the metrics doc, the models, and the BI layer. If one exists, reuse it, or change it in place with its owner. If two exist and differ, stop and reconcile them before adding a third.

Name the metric by its business term. If two departments use one word for different things, they are two metrics with two names.

The sign you skipped this: two reports that should agree and do not.
