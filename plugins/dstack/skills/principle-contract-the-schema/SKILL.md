---
name: principle-contract-the-schema
description: "Apply when a table, view, or file is read by another team, job, or tool. The column names, types, nullability, and key are a promise, enforced where the data enters."
user-invocable: false
---

# Contract the Schema

A shared table is an API. Write down its columns, types, nullability, and key, and enforce them at the boundary where data enters or where one layer hands off to the next, not downstream.

Inside a layer, trust the contract and skip re-validation. At the edge (an extract from a source system, a file landing, a layer handoff), parse into the declared types and fail loud on a mismatch. Do not coerce silently, and do not widen a type to make a load pass.

A change that breaks the contract is a new version with a migration, never an edit in place. Follow the **expand-then-contract** principle skill.

The test: if an upstream column changed type tonight, would this fail at the edge with a clear error, or pass and corrupt a report next week?
