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
- `opening record|list|summary|fleet|delay` — movable-span passages and delay.
- `budget create|list`.
- `material add|list|move|history|value`.
- `scour record|list|trend|alerts`.

## Planning and analysis

- `programme due|schedule` — bulk inspection scheduling.
- `forecast element|bridge|severe`.
- `priority defects|backlog|work|budget` — budget picks the exact
  highest-scoring defect set a stated spend can clear.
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
- `analytics recurrence|estimates|condition-trend|condition-transitions|ageing|closure-impact|latency|severity|cycle-time`.
- `report summary|condition|health|audit`.
- `calc <name>` — screening calculations over stated inputs, not
  stored rows, grouped by structure, foundations, hydraulics,
  seismic, erection, and operations. Run `calc --help` for the
  current leaf list; each states its factors and names the
  binding failure mode.

## Component registers

- `joint add|reading|list|assess|attention|status` — expansion joints;
  sealing is reversible, replacement and removal are terminal.
- `bearing add|reading|list|assess|programme|status` — bearings and
  the replacement programme costed by due year.
- `coating add|reading|list|assess|programme|status` — protective
  coatings and the recoat programme.
- `drainage add|reading|list|assess|attention|status` — deck drainage
  checked against the design storm.
- `barrier add|impact|repair|list|assess|attention|status` — safety
  barriers, impact damage, and containment against traffic exposure.
- `cable add|reading|list|assess|attention|fan|status` — stay cables,
  tension drift from design, broken wires, and fan load by plane.
- `fatigue add|reading|list|assess|attention|status` — fatigue-prone
  details, S-N remaining life, and crack growth to critical length.
- `cathodic add|reading|list|assess|attention|programme|status` —
  cathodic protection potentials against the -850 mV criterion,
  overprotection below -1100 mV, and anode renewal by due year.
- `seismic add|reading|list|assess|attention|status` — seismic
  dampers and restrainers, displacement and force utilisation
  against design capacity, and remaining travel.
- `tendon add|reading|list|assess|attention|status` —
  post-tensioning tendons, lift-off force against jacking force,
  broken strands raising stress on the survivors, grout voids.
- `settlement add|reading|list|assess|attention|status` —
  foundation levelling points, total and rate of settlement,
  angular distortion across the adjacent span, support tilt.
- `surfacing add|reading|list|assess|attention|programme|status` —
  deck surfacing layers, skid resistance against the required
  value, wheel-path rutting, delamination, remaining design
  life, and the costed resurfacing programme by due year.
- `fender add|reading|list|assess|attention|status` — marine
  fenders on navigation piers, deflection as a share of the
  rated travel, estimated reaction and absorbed energy,
  permanent set, and frontal panel damage.
- `anchor add|reading|list|assess|attention|status` — ground
  anchors in abutments and retaining walls, lift-off load
  retained against lock-off, head displacement, and strand
  corrosion at the head.
- `sensor add|reading|list|assess|attention|status` — structural
  health monitoring instruments, calibration currency, battery,
  data completeness, and drift against a reference.
- `lighting add|reading|list|assess|attention|programme|status` —
  deck lighting units, average and minimum lux against the required
  illuminance, uniformity, lamp outages, and the relamp programme
  costed by due year.
- `dehumidification add|reading|list|assess|attention|programme|status`
  — plant drying enclosed steel, relative humidity against the
  target for the protected space, corrosion risk above sixty
  percent, downtime reliability, and the renewal programme.
- `access add|reading|list|assess|attention|programme|status` —
  underbridge units and gantries, proof load against rated load,
  deflection against reach, corrosion grounding, and renewal.
- `machinery add|reading|list|assess|attention|programme|status` —
  movable-span drives, gearboxes, brakes, and span locks, motor
  current against rating, vibration, oil temperature, operating
  hours, and the renewal programme costed by due year.
- `navmark add|reading|list|assess|attention|programme|status` —
  pier and channel lights, dayboards, and fog signals, visible
  range against requirement, battery voltage and autonomy,
  outage hours, and the renewal programme costed by due year.
- `tide add|reading|list|assess|attention|programme|status` —
  tide gauges against their alert datum, rate of rise and hours
  to alert, battery and telemetry signal, and the renewal
  programme costed by due year.
- `component attention|risk|cashflow|trend|crossings|channel|channels`
  — urgent components across all registers, bridges ranked by
  weighted component risk, combined renewal cashflow across every
  register programme, reading-trend projection to each register's
  alert threshold, fleet threshold crossings inside a horizon, and
  channel readiness from span machinery and navigation marks.
- `planning allocate --budget <amount>` — exact budget allocation over
  draft work orders.

Retired components (`replaced` or `removed`) leave attention lists
and programmes and refuse new readings; a successor is registered
fresh so its history starts clean.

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
