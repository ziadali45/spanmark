# Command reference

Global options come before the command group:

```bash
spanmark --db bridges.db --actor alice --json <group> <command>
```

`--db` defaults to `spanmark.db` (or `$SPANMARK_DB`). `--actor` is
required for mutations and recorded in the audit trail. `--json`
prints machine-readable output; without it, output is `key: value`
lines. Exit codes: 0 answered, 1 negative answer (not found,
conflict, invalid state), 2 unusable input or environment.

## Register

- `bridge add|list|show|status` — the bridge register.
- `span add|list`, `element add|condition|list` — structure.
- `contractor add|list|activate|deactivate`.
- `crew add|list|book|done|cancel|schedule`.
- `document register|list|expiring|coverage`.
- `traffic record|exposure|growth|busiest`.
- `sign install|list|mismatches|poor`.

## Operations

- `inspection schedule|start|cancel|complete|list|overdue`.
- `finding record|amend|list|worst`.
- `defect report|status|list` — severity 1 is most severe.
- `rating record|current|list|expiring`.
- `permit issue|use|expire|revoke|list`.
- `work create|approve|start|cancel|assign|complete|list`.
- `closure plan|activate|lift|cancel|list`.
- `budget create|list`.
- `material add|list|move|history|value`.
- `scour record|list|trend|alerts`.

## Planning and analysis

- `programme due|schedule` — bulk inspection scheduling.
- `forecast element|bridge|severe`.
- `priority defects|backlog|work`.
- `quality report` — all register gaps in one answer.
- `planning burn|calendar|digest`.
- `schedule contractor|overlaps|bridge`.
- `renewal candidates|programme`.
- `risk bridge|ranking|bands`.
- `value bridge|network|lifecycle`.
- `cost inspection|programme`.
- `compare bridges <id> <id> --as-of <date>`.
- `portfolio owners|routes|ages|materials|oldest|longest`.
- `performance contractors|inspectors|bridge-cost`.
- `analytics recurrence|estimates|condition-trend|ageing|closure-impact`.
- `report summary|condition|health|audit`.

## Data and system

- `data export|import-bridges|backup|import-structure|verify-backup`.
- `csv bridges|defects|work|import-bridges`.
- `audit actors|history|between|recent`.
- `notify digest --as-of <date>` — plain-text digest.
- `system health|metrics`.
- `demo seed` — small demonstration network, empty register only.

Dates are ISO `YYYY-MM-DD`. Money options accept decimal amounts
(`--estimate 1250.50`) and are stored as integer cents; fractional
cents are refused rather than rounded.
