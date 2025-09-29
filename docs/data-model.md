# Data model

One SQLite database. Money is integer cents, dates are ISO text,
and every mutation writes an `audit_log` row in the same transaction.

## Core register

| Table | Holds | Key rules |
| --- | --- | --- |
| `bridges` | code, name, route, crossing, year, geometry, owner, status | code unique; retired is terminal |
| `spans` | bridge, number, length, type, material, clearance | number unique per bridge; lengths sum to at most the bridge |
| `elements` | span, kind, quantity, unit, cs1-cs4 | condition states sum to quantity |
| `contractors` | code, name, licence, insurance expiry, active | assignable only while insured |
| `crews` / `crew_bookings` | in-house crews and work bookings | no overlapping active bookings |
| `documents` | bridge document references with expiry | reference unique per bridge |
| `signs` | posted signs and condition | load legend must parse as tonnes |
| `traffic_counts` | vehicles/day, truck share, method | latest count drives exposure |

## Operations

| Table | Holds | Key rules |
| --- | --- | --- |
| `inspections` | kind, inspector, scheduled/due, status, condition, next due | one open inspection per kind per bridge |
| `findings` | element condition per inspection | one finding per element per inspection |
| `defects` | element, category, severity 1-4, status, estimate | closes only via repair or monitoring |
| `load_ratings` | inventory/operating/posted tonnes, engineer, validity | posted and inventory nest under operating |
| `permits` | vehicle, gross/axle tonnes, validity, fee | gross within operating rating |
| `budgets` | fiscal year, category, allocated cents | unique per year and category |
| `work_orders` | bridge, defect, contractor, budget, estimate/actual | approval fits budget remaining |
| `closures` | kind, dates, reason, detour, status | full closures never overlap |
| `materials` / `material_moves` | stock balance and movements | stock never negative |
| `scour_readings` | pier, depth, method, date | alert at 2 m latest depth |
| `audit_log` | actor, action, entity, detail, timestamp | written with every mutation |

## Component registers

Twenty-six component registers share one spine (`registers.py`):
each component row carries bridge, code, condition, location,
and installed date; each reading row carries the measured
values, date, and reader. Registers: joints, bearings,
coatings, drainage, barriers, cables, fatigue details,
cathodic systems, seismic devices, tendons, settlement points,
surfacing layers, fenders, anchors, sensors, lighting units,
dehumidification plant, access equipment, movable-span
machinery, navigation marks, tide gauges, drainage pumps,
standby generators, weigh-in-motion stations, traffic signals,
and barrier machines. Status
transitions are guarded per register; terminal states never
return. Assessments judge the latest reading, and renewal
programmes cost the components whose remaining life falls
inside the horizon.

## Derived views (not stored)

- Budget committed/spent/remaining: aggregated from work orders.
- Bridge health index: deterioration, severe defects, latest
  inspection condition (see `reports.bridge_health`).
- Risk score: health, traffic exposure, overdue inspection,
  rating expiry, age (see `risk.bridge_risk`).
- Replacement value: deck area by span type unit rates, depreciated
  by health index (see `economics.replacement_value`).
- Deterioration forecast: annual condition-state transition rates
  by element kind (see `forecast.project_states`).

Derived values are computed on read so they cannot drift from the
records they summarise.
