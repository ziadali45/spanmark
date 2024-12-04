# Operations guide

## Daily rhythm

```bash
spanmark --db bridges.db planning digest --as-of 2026-03-01
spanmark --db bridges.db inspection overdue --as-of 2026-03-01
spanmark --db bridges.db priority defects --as-of 2026-03-01
spanmark --db bridges.db quality report --as-of 2026-03-01
```

The digest combines overdue inspections, upcoming inspections,
expiring load ratings, and expiring contractor insurance inside a
90-day horizon (`--horizon-days` to change it).

## Inspection programme

```bash
spanmark --db bridges.db programme due --kind routine --as-of 2026-03-01
spanmark --db bridges.db --actor alice programme schedule \
  --kind routine --inspector ivy \
  --scheduled-on 2026-03-15 --due-on 2026-04-15
```

Bulk scheduling only creates inspections for bridges that are due
and have no open inspection of that kind. It reports exactly how
many were created and for which bridges.

## Work and money

1. Create the budget for the fiscal year and category.
2. Create the work order against a bridge (and defect, if any).
3. Approve it: approval checks the estimate against the budget's
   remaining money inside the transaction.
4. Assign a contractor whose insurance covers the start date, or
   book an in-house crew (double-booking is refused).
5. Start, then complete with the actual cost. Completing repairs
   the linked defect; cancelling returns it to the open backlog.

```bash
spanmark --db bridges.db budget list --fiscal-year 2026
spanmark --db bridges.db planning burn --fiscal-year 2026 --as-of 2026-07-02
```

Burn ratio compares budget utilisation with the share of the fiscal
year elapsed; above 1.0 means spending ahead of pace.

## Component attention

```bash
spanmark --db bridges.db component attention --as-of 2026-03-01
spanmark --db bridges.db component risk --as-of 2026-03-01
spanmark --db bridges.db component cashflow --as-of 2026-03-01 --horizon-years 10
```

Attention lists every register component in an urgent state;
risk ranks bridges by severity-weighted urgent states; cashflow
folds every renewal programme into cost by year. Screening
calculations (`calc <name>`) answer one-off engineering
questions over stated inputs without touching the register.

## Closures and permits

A full closure needs a detour and cannot overlap any other closure
on the same bridge. Activating a full closure marks the bridge
closed; lifting it leaves the bridge restricted until an operator
reopens it.

Overweight permits require a current load rating covering the gross
weight at operating level. The fee is a base charge plus a per-tonne
charge above the posted limit.

## Backup and restore

```bash
spanmark --db bridges.db data backup backups/bridges-2026-03-01.db
spanmark --db bridges.db data verify-backup backups/bridges-2026-03-01.db
spanmark --db bridges.db system health
```

Backups are created with mode `0600` and verification runs SQLite's
integrity check plus table counts. Restore by pointing `--db` at
the backup file; migrations apply automatically if it is older.

## Demo data

```bash
spanmark --db demo.db --actor alice demo seed
spanmark --db demo.db report summary --as-of 2026-03-01
```

Seeding refuses to run on a register that already has bridges.
