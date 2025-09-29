# Runbook

## Something looks wrong with the numbers

1. Check the database itself: `spanmark --db bridges.db system health`.
2. Check register gaps: `quality report --as-of <today>`.
3. Check who changed what: `audit recent --limit 50`, then
   `audit history <entity> <id>` for the record in question.
4. Derived numbers (health, risk, budget remaining) are computed
   from source records on read. If a derived number surprises you,
   inspect the source records it summarises; do not edit totals.

## An inspection is overdue

`inspection overdue --as-of <today>` lists open inspections past
due with whole days overdue. Schedule replacements through
`programme schedule` or complete/cancel the existing inspection.
Completing late is allowed; the next due date derives from the
completion date, so the cycle does not compress.

## A work order cannot be approved

Approval fails when the estimate exceeds the budget's remaining
money. Check `budget list --fiscal-year <year>` for committed and
spent amounts. Either increase the allocation with a new budget
record for a different category, reduce the estimate by cancelling
and recreating the order, or complete/cancel other committed work.

## A contractor cannot be assigned

Assignment requires active status and insurance covering the start
date. Check `contractor list` and the insurance expiry. Renewing
insurance means registering the new expiry; there is no silent
override, by design.

## A full closure conflicts

Full closures cannot overlap any other closure on the same bridge.
`planning calendar` shows the window; move the new closure or
cancel the conflicting planned closure first.

## A component register shows urgent states

`component attention --as-of <today>` lists every urgent
component across the twenty-six registers; `component risk`
ranks bridges by severity-weighted urgency. An urgent state
is judged from the latest reading, so first check the reading
is current (`component trend <register> <id>` shows the
series), then the component's own assess command for the
binding number. Renewal timing and cost come from
`component cashflow`; screening questions over stated inputs
belong to `calc <name>`, which never mutates the register.

## Database file problems

- The database and backups are mode `0600`. If another user cannot
  open the file, that is the permission model working.
- Verify a backup before relying on it: `data verify-backup <path>`
  runs the integrity check and table counts.
- Restore by pointing `--db` at the backup. Older backups gain new
  tables through append-only migrations on first open.
- Never edit the SQLite file by hand to fix a record; use the CLI
  so the audit trail stays complete.

## Error codes

| Code | Exit | Meaning |
| --- | --- | --- |
| `not_found` | 1 | referenced record does not exist |
| `conflict` | 1 | uniqueness or overlap conflict |
| `invalid_state` | 1 | transition not allowed from current status |
| `validation_error` | 2 | input fails a value rule |
| `environment_error` | 2 | database or file cannot be used |
