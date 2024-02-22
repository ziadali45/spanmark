# Architecture

## Layers

```text
cli.py / cli_ops.py   parse -> call one domain function -> format
        |
domain modules        bridges, structure, contractors, inspections,
                      defects, ratings, budgets, work_orders,
                      closures, reports, transfer
        |
store.py              SQLite, migrations, transaction boundary, audit
schema.py             append-only migrations
validation.py         one home for text/date/money/code rules
errors.py             typed errors with stable codes and exit codes
observability.py      structlog, Prometheus counters, optional Sentry
```

Renderers format only. Derivations (next due dates, budget remaining,
health index) live in the domain modules so the CLI, tests, and any
future caller share one definition.

## Transactions

`Store.transaction()` is the single boundary for multi-row writes.
Nested calls join the outer transaction. Writers take
`BEGIN IMMEDIATE`, and check-then-write rules (budget remaining on
approval, closure overlap, duplicate open inspection) re-read inside
that lock, closing the check/write race.

Imports run in one transaction with a savepoint per row; the first
bad row aborts the whole import with its position in the message.

## Data

- Money is integer cents; decimal input is parsed exactly and
  fractional cents are refused.
- Dates are ISO text (`YYYY-MM-DD`), compared lexicographically in
  SQL and as `datetime.date` in Python.
- Aggregations (budget utilisation, condition shares, overdue days,
  network summary) run in SQL, not by loading tables into Python.
- Optional filters are nullable bound parameters; IN-lists, where
  needed, bind as one JSON parameter via `json_each`.

## Errors and exit codes

`SpanError` subclasses carry a stable `code` and an `exit_code`:
1 for negative answers (not found, conflict, invalid state), 2 for
unusable input or environment (validation, unreadable database).
The CLI prints the code and message; with `--json` the error is a
JSON object on stderr.

## Migrations

`schema.MIGRATIONS` is append-only and contiguous from 1. Each
migration applies atomically and is recorded in `schema_migrations`.
A shipped migration is never edited; corrections arrive as a new one.
