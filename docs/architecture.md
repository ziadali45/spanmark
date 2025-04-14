# Architecture

## Layers

```text
cli.py                parser, handler registry, rendering, exit codes
cli_ops.py            operations command groups
cli_views.py          register/planning/analysis command groups
cli_calc.py           screening calculation leaves from one spec table
        |
domain modules        bridges, structure, contractors, inspections,
                      defects, ratings, budgets, work_orders,
                      closures, reports, transfer, permits, findings,
                      crews, documents, traffic, signs, materials,
                      scour, csv_transfer
component registers   joints, bearings, coatings, drainage, barriers,
                      cables, fatigue, cathodic, seismic, tendons,
                      settlement, surfacing, fenders, anchors,
                      sensors, lighting, dehumidification, access,
                      machinery, navmarks
                      (one shared spine in registers.py)
screening modules     wind, thermal, ice, navigation, pedestrian,
                      response, spectrum, hydraulics, durability,
                      prestress, geometry, lightning, fire,
                      collision, corrosion, concrete, snow,
                      waterproofing, rating_factor, slab, arch,
                      suspension, truss, foundation, retaining,
                      approach, composite, expansion, grout,
                      anchorage, parapet, crack, shear, flexure,
                      column, deflection, distribution,
                      earthworks, groundwater, rockfall
analysis modules      forecast, programme, prioritisation, quality,
                      performance, portfolio, planning, risk,
                      economics, analytics, scheduling, renewal,
                      comparison, inspection_cost, element_history,
                      outlook, audit_report, notifications, health
        |
store.py              SQLite, migrations, transaction boundary, audit
schema.py             append-only migrations (currently 1-29)
validation.py         one home for text/date/money/code rules and
                      shared screening banding
transitions.py        shared state-transition guard
errors.py             typed errors with stable codes and exit codes
observability.py      structlog, Prometheus counters, optional Sentry
```

Command modules register handlers against the registry in `cli.py`
on import; `build_parser` imports them after defining the registry.
A test walks every leaf parser and asserts a handler exists, so a
command cannot be declared without an implementation.

Analysis modules never write. They compose domain reads and SQL
aggregations, so a derived answer (risk, renewal cost, outlook)
cannot drift from the records it summarises. Planning rates and
transition rates live in the module that uses them, named as
planning figures rather than measurements.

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
