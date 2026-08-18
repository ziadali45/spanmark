# Spanmark

Bridge inspection and maintenance operations for a small bridge
authority: the bridge register, spans and elements with condition
states, inspection programme, defects, load ratings, work orders
against budgets, closures, contractors, and network reporting.
One SQLite database, one CLI, no server to run.

## Install

Requires Python 3.10 or newer; CI tests 3.10, 3.11, and
3.12, and `uv.lock` is resolved against that range, so
`uv sync --locked` reproduces the tested dependency set
on any of them.

```bash
uv sync --locked
uv run spanmark --help
```

Or with pip:

```bash
pip install .
spanmark --help
```

## Quick start

Every mutation needs `--actor` (who is doing it; recorded in the audit
trail). Add `--json` anywhere before the command group for machine
output. Money is written as decimal amounts (`1250.00`) and stored as
integer cents; fractional cents are refused.

```bash
spanmark --db bridges.db --actor alice bridge add \
  --code BR-001 --name "River Crossing" --route R9 \
  --crossing "River A" --year-built 1985 --length-m 120 \
  --width-m 11 --lanes 2 --owner County

spanmark --db bridges.db --actor alice span add 1 \
  --number 1 --length-m 60 --structure-type beam \
  --material steel --clearance-m 5.5

spanmark --db bridges.db --actor alice element add 1 \
  --kind deck --quantity 100 --unit m2 \
  --cs1 70 --cs2 20 --cs3 8 --cs4 2

spanmark --db bridges.db --actor alice inspection schedule 1 \
  --kind routine --inspector ivy \
  --scheduled-on 2026-01-10 --due-on 2026-02-10

spanmark --db bridges.db report summary --as-of 2026-03-01
spanmark --db bridges.db report health 1
```

## Command groups

| Group | Purpose |
| --- | --- |
| `bridge` | register, list/search, status transitions |
| `span` | spans of a bridge (lengths may not exceed the bridge) |
| `element` | elements with cs1-cs4 condition quantities |
| `contractor` | contractors, licence and insurance expiry |
| `inspection` | schedule, start, complete, cancel, overdue |
| `defect` | report and lifecycle (open to closed via repair) |
| `rating` | load ratings, current rating, expiring ratings |
| `work` | work orders: approve against budget, assign, complete |
| `closure` | full/partial/lane closures with overlap conflicts |
| `opening` | movable-span opening log, vessel passages, road delay summary |
| `budget` | fiscal-year budgets with committed/spent utilisation |
| `report` | network summary, condition shares, health, audit |
| `data` | JSON export, validated import, backup and verification |
| `permit` | overweight permits against the load rating |
| `finding` | element findings per inspection |
| `forecast` | deterioration projection, years until severe |
| `programme` | inspection due list and bulk scheduling |
| `priority` / `quality` | backlog ranking and data-quality checks |
| `csv` / `performance` | CSV registers; contractor and cost history |
| `portfolio` / `planning` | owner/route/age views; burn, calendar, digest |
| `crew` / `document` | crew bookings; document register |
| `traffic` / `sign` | traffic exposure; posted-sign mismatches |
| `risk` / `value` | risk ranking; replacement and lifecycle cost |
| `material` / `scour` | materials stock; scour readings and alerts |
| `analytics` | recurrence, estimate accuracy, condition trend |
| `demo` / `audit` / `system` / `notify` | demo seed, audit, health, digest |
| `schedule` / `renewal` | work calendars; renewal candidates |
| `compare` / `cost` | bridge comparison; inspection cost |
| `history` / `outlook` | element timeline; budget outlook |
| `joint` / `bearing` | expansion-joint gaps; bearing offsets and replacement |
| `coating` / `component` | coating breakdown and recoats; component attention, risk, cashflow, `component trend <register> <id>`, channel readiness |
| `drainage` / `barrier` | deck drainage vs design storm; barrier containment and impacts |
| `cable` | stay-cable tension drift, broken wires, fan load by plane |
| `fatigue` / `cathodic` | fatigue detail life and crack growth; cathodic potentials and anode renewal |
| `seismic` | damper and restrainer utilisation, remaining travel |
| `tendon` | post-tensioning lift-off force, prestress loss, broken strands, grout voids |
| `settlement` | foundation levelling, settlement rate, angular distortion, tilt |
| `surfacing` | deck surfacing skid resistance, rutting, delamination, resurfacing programme |
| `fender` | marine fender deflection, reaction and energy utilisation, permanent set |
| `anchor` | ground anchor lift-off load loss, head displacement, strand corrosion |
| `sensor` | monitoring sensor calibration, battery, completeness, drift |
| `lighting` | deck lighting lux surveys, uniformity, outages, relamp programme |
| `dehumidification` | enclosed-space humidity against target, corrosion risk, plant renewal |
| `access` | underbridge unit proof load, deflection, corrosion grounding, renewal |
| `machinery` | movable-span drive current, vibration, oil temperature, renewal |
| `navmark` | navigation mark visible range, battery, outage, renewal |
| `tide` | tide gauge water level against alert datum, rate of rise, renewal |
| `calc` | screening calculations over stated inputs, each naming its binding failure mode; run `calc --help` for the leaf list |

Run `spanmark <group> <command> --help` for exact flags.

## Engineering calculations

Beyond the register, Spanmark ships a calculation library of
small, independently tested modules that answer one engineering
question each from stated inputs and name the binding state.
They are importable without the database:

```python
from spanmark.truss_member import buckling_capacity

result = buckling_capacity(
    member_length_m=6.0,
    radius_of_gyration_mm=80.0,
    cross_section_mm2=8000.0,
)
print(result["state"], result["buckling_capacity_kn"])
```

The library covers, among other areas:

- Structural screening: arch thrust, stay and suspension cable
  tension, truss and plate-girder buckling, box-girder torsion,
  bearing pads, movement joints, and influence lines.
- Deterioration and durability: chloride arrival, carbonation,
  coating and galvanizing life, fatigue spectra with rainflow
  counting, scour protection, and crack monitoring.
- Inspection planning: campaign routing with crew-day balance,
  defect triage under budget, access-method selection, drone
  and robotic survey coverage, and sensor placement.
- Whole-life economics: depreciated replacement value, funding
  backlog trajectories, carbon accounting, value engineering,
  and concession handback condition.
- Risk and resilience: fragility curves, Monte Carlo cost
  percentiles, flood and climate adaptation checks, vehicle
  incursion, and business-continuity capacity.

Every calculation validates its inputs with typed errors and
returns a dictionary whose `state` field names the governing
condition, so callers can branch on the state rather than
re-deriving thresholds.

## Exit codes

- `0` answered
- `1` negative or partial answer (not found, conflict, invalid state)
- `2` unusable input or environment (validation, unreadable database)

Errors print a stable code, for example `error [not_found]: ...`, or a
JSON object with `--json`.

## Rules worth knowing

- Element condition states cs1..cs4 must sum to the element quantity.
- Completing an inspection derives the next due date from the
  completion date and the kind's interval.
- Load ratings nest: posted <= operating and inventory <= operating.
- Approving a work order checks the estimate against the budget's
  remaining money inside the same transaction.
- A contractor can only be assigned work starting while their
  insurance is in force.
- A full closure needs a detour and may not overlap any other closure.
- Retired bridges leave the programme: no new spans, inspections, or
  closures, and retirement is refused with open work orders.

## Architecture

Three layers, one direction of dependency. The `cli_*` modules parse
arguments and format answers; they hold no domain rules. Domain
modules (`bridges`, `inspections`, `work_orders`, `closures`, and the
engineering calculators) own validation and state transitions and
return plain dictionaries with a `state` field. `store.py` owns the
SQLite connection, the transaction boundary (`BEGIN IMMEDIATE`, nested
savepoints), identifier allowlists for table/order/where fragments,
and the audit choke point every mutation passes through. Values are
always bound parameters; only allowlisted identifiers reach SQL text.

Data movement is deliberately boring: `data export` writes every
register table (the export list is derived from the store allowlist,
so new tables cannot drop out), bridge/structure import validates the
document against a JSON schema and inserts all-or-nothing with a
savepoint per row, and re-importing an existing bridge code is
refused rather than duplicated. Backups are file copies verified by
SQLite integrity check plus per-table counts. There is no server, no
network listener, and no authentication layer: `--actor` is audit
attribution, and file permissions on the database are the boundary
(see `SECURITY.md`).

## Development

```bash
uv sync --extra dev
uv run pytest
uv run ruff check src tests tools
uv run ruff format --check src tests tools
uv run mypy src
uv run python tools/check_duplication.py src
```

See `docs/architecture.md` for layering, `docs/commands.md` for the
full command map, `docs/operations.md` for the daily rhythm,
`docs/data-model.md` for tables and derived views, and
`docs/runbook.md` when a number looks wrong. `CONTRIBUTING.md`
covers the change process; security notes live in `SECURITY.md`.

## Licence

MIT. See `LICENSE`.
