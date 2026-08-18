# Changelog

All notable changes to Spanmark are documented here. The format is
based on Keep a Changelog, and versions follow semantic versioning.

## [Unreleased]

## [1.0.0] - 2026-12-28

### Added

- Final structural, geotechnical, environmental, and
  operations modules, completing the calculator
  catalogue with exact-value state-branch tests.
- Architecture and data-movement section in the
  README.

### Changed

- Trends and analytics split into focused modules
  (fit, tests, diagnostics, projection; sampling,
  inference, distribution) with the public API
  preserved through re-exports.
- Test coverage raised to the enforced 98% floor
  with state-branch tests across the catalogue.

### Fixed

- JSON export and backup verification now cover
  every register table, derived from the store
  allowlist so new tables cannot drop out.

## [0.14.0] - 2026-12-28

### Added

- Structural modules for stays, arches, boxes, plate
  girders, orthotropic decks, towers, segmental and
  movable spans, with exact-value tests.
- Algorithm modules for influence lines, possession
  critical paths, Markov deterioration, knapsack
  intervention selection, sensor coverage, network
  redundancy, detour routing, rainflow counting, and
  reliability, fragility, and expected-loss models.
- Shared positive and nonnegative field validation
  spines replacing repeated bound checks.

### Fixed

- Store row queries allowlist where fragments to
  plain comparison lists.
- README command table lists the component trend
  command the runbook cites.

## [0.13.0] - 2026-12-28

### Added

- Programme, risk, forecast, economics, planning,
  analytics, and trends calculations with exact-value
  tests and `calc` leaves, covering mobilisation,
  contingency, calibration, waste, leverage, and
  forecastability.
- Shared validation spines for confidence levels,
  sample, population, fleet, month, week, and day
  counts, replacing repeated bound checks.

### Fixed

- Backup verification guards table identifiers against
  the allowlist before interpolation.
- Duplication ceiling ratcheted down to 17.0 percent.

## [0.12.0] - 2026-12-28

### Added

- Screening calculations with exact-value tests and `calc`
  leaves: ponding, sediment, freeze-thaw, oxide jacking,
  bearing pressure, wind uplift, earth pressure, rain-wind,
  thermal gradient, modal mass, approach slab, parapet,
  shrinkage, ratcheting, crane tie, drivability, geotextile,
  peer benchmark, transition taper, two-way slab, bearing
  seat, grout bed, saddle strand, apron, anode life, guide
  wear, buffeting, catch ditch, ballast, alkali-silica,
  sliding balance, axle spectrum, pile group, restrainer,
  hanger redistribution, vortex, anchorage socket, arch
  spread, fish passage, crack growth, lateral spreading,
  rating sensitivity, creep redistribution, delamination
  growth, cutoff wall, sulfate penetration, crash cushion,
  pumping energy, flutter upgrade, mesh corrosion, socket
  corrosion, chloride treatment, CFRP strengthening, stud
  spacing, winter salt, rainfall trigger, mix carbon,
  formwork reuse, hail damage, grout treatment, and closure
  delay.
- Shared screening spine: table lookup with stated fallback,
  named-row lookup, band classification, and band values in
  the validation module, replacing repeated per-module walks.

### Fixed

- Life fields no longer shadow the assessment state when
  unpacked into register assessments.
- Duplication ceiling tightened to 18.85%.

## [0.11.0] - 2026-12-28

### Added

- Verdict (`state`) on every register attention sweep,
  renewal programme, fleet readiness view, health row, and
  scored risk row, through the shared `state_result` spine.
- Planning and operations calculations: health decomposition,
  closure burden, estimate maturity, record completeness,
  condition-state balance, traffic-count reliability, posting
  consistency, permit burden, audit coverage, demo fidelity,
  inspector agreement, CSV import readiness, backup posture,
  lifecycle-table health, risk-score stability, closure
  calendar collision, report freshness, unit-rate sensitivity,
  trend coverage, allocation regret, register breadth,
  variance credibility, rate-card age, database growth, digest
  burden, and quality-issue ageing — each as a `calc` leaf
  with exact-value tests.
- Shared fleet verdict summary in the register spine, used by
  pump, tide-gauge, and machinery fleet readiness.

### Fixed

- Dead parameter in the work-order transition guard; register
  counts in the runbook and data model (twenty-six registers).
- Duplication ceiling tightened to 18.9%.

## [0.10.0] - 2026-12-28

### Added

- Drainage pump, standby generator, weigh-in-motion, traffic
  signal, and barrier machine registers with readings, dated
  assessment, attention sweeps, renewal programmes, demo
  seeding, and trend series.
- Screening calculations for wind galloping and flutter,
  vortex lock-in, gust response, rain-wind stay vibration,
  creep, shrinkage, chloride and carbonation fronts,
  freeze-thaw scaling, thermal gradient, seepage, sulfate
  and alkali-silica exposure, consolidation, overturning,
  bearing pressure, uplift, pile-group efficiency, modal
  mass, and wind uplift on light decks.
- Cross-register health summary across every component
  register.

### Changed

- Component registers share register, reading, assessment,
  attention, and renewal factories; duplicated register
  wrappers deleted into the shared spine.
- Fleet trend crossings batch to two queries per register
  instead of one trend query set per component.
- The store waits up to five seconds for a busy writer
  instead of failing on a locked database.

### Fixed

- Duplicate `pile-group` calculation leaf renamed
  `pile-group-efficiency`; the parser builds cleanly again.

## [0.9.0] - 2026-12-27

### Added

- Earthworks slope and compaction, groundwater uplift,
  flotation and drawdown, rockfall catch-fence, erosion
  degradation, and culvert inlet/outlet screening
  calculations.
- Further screening calculations across erection, seismic,
  foundations, hydraulics, and operations: elastomeric pads,
  falsework, jacking, launching, cofferdams, downdrag, stay
  vibration, pile and anchor testing, isolation, berthing,
  crane lifts, cantilever erection, deicing, utility pipes,
  fish passage, weigh-in-motion, crash cushions, work zones,
  pump stations, formwork, gabions, geotextiles,
  liquefaction, restrainers, stud fatigue, tendon lift-off,
  pounding, geofoam, wildlife crossings, earthing,
  construction vibration, rope access, containment, bearing
  anchor bolts, seismic stops, apron filter layers, tendon
  deviators, lightning down conductors, fresh-concrete
  vibration, blast venting, fall clearance, wildlife
  fencing, geofoam sliding, pounding bumpers, tendon
  re-stressing, isolator recentering, fender panels,
  tandem lifts, closure pours, launch guides, and
  cofferdam dewatering.

## [0.8.0] - 2026-12-27

### Added

- Access equipment register for underbridge units and gantries:
  proof readings judged as load against rated capacity,
  deflection against reach, and corrosion grounding, plus a
  costed renewal programme; included in component attention,
  risk ranking, cashflow, quality checks, and corrosion trends.
- Bridge component risk ranking (`component risk`) weighting
  urgent states by severity, and combined renewal cashflow now
  folds in surfacing, lighting, dehumidification, cathodic, and
  access programmes beside bearings and coatings.
- Screening calculation catalogue (`calc`) widened: prestress
  losses, geometry, lightning, collision, corrosion, concrete
  maturity, snow, seismic spectrum, waterproofing life, load
  rating, slab punching, arch thrust, suspension cable,
  foundation bearing, scour margin, retaining stability,
  approach settlement, expansion movement budget, duct grout
  take, anchorage bursting, parapet height and openings,
  crack width by exposure, beam shear and torsion, flexure
  ductility, column slenderness, deflection and camber, and
  transverse load distribution, each stating its factors.
- Depth in existing registers: bearing movement and jacking,
  joint preset and seal range, cable vibration, sign
  retroreflectivity, traffic axle damage and growth forecast,
  drainage runoff and scupper spacing, elastomeric bearing
  strain, pot bearing rotation, barrier working width,
  coating adhesion, lighting energy, sensor battery life, and
  surfacing aquaplaning onset.

## [0.7.0] - 2026-12-27

### Added

- Dehumidification register for plant drying enclosed steel:
  climate readings judged as relative humidity against the
  protected space target, corrosion risk, downtime reliability,
  and remaining design life, plus a costed renewal programme;
  included in component attention and quality checks.
- Deck lighting register with lux surveys, uniformity, outages,
  and a costed relamp programme; included in component
  attention and quality checks.

## [0.6.0] - 2026-12-27

### Added

- Post-tensioning tendon register with lift-off readings judged as
  stress on the surviving strands, prestress loss against the
  jacking force, and grout void share; included in component
  attention and quality checks.
- Concrete durability forecasts: carbonation and chloride fronts
  calibrated from one survey, remaining initiation life, and
  resistivity corrosion-rate classes.
- Foundation settlement register with levelling readings judged as
  total movement against the allowable, rate, angular distortion
  across the adjacent span, and support tilt; included in
  component attention and quality checks.
- Waterway hydraulics: blockage share, contracted velocity,
  afflux, effective freeboard, debris-clearance gain, pier drag,
  and Froude flow regime.
- Deck surfacing register with survey readings judged as skid
  resistance against the required value, wheel-path rutting,
  delamination share, and remaining design life, plus a costed
  resurfacing programme; included in component attention and
  quality checks.
- Wind action calculations: dynamic pressure, gust scaling,
  deck wind load, vortex shedding and lock-in speed, Scruton
  number, vehicle overturning ratio, and a flutter-margin
  screening assessment.
- Marine fender register with deflection readings judged as a
  share of rated travel, estimated reaction and absorbed
  energy, permanent set, and panel damage, plus berthing
  energy from vessel mass and approach velocity; included in
  component attention and quality checks.
- Thermal action calculations: free expansion and movement
  range by material, bearing installation preset, gradient
  stress, restraint force from seized movement details, and
  joint capacity assessment.
- Ice action calculations: floe mass and impact force,
  crushing and thermal thrust on piers, waterline abrasion
  rate, and a pier assessment against capacity and cover.
- Ground anchor register with lift-off readings judged as
  load lost against lock-off, design utilisation, head
  displacement, and strand corrosion; included in component
  attention and quality checks.
- Monitoring sensor register with health readings judged as
  calibration currency, battery, data completeness, and drift;
  included in component attention and quality checks.
- Navigation screening: air-draft clearance at highest water,
  channel width against vessel beam, collision energy and pier
  impact force, and aberrancy probability.
- Pedestrian vibration screening: pacing bands, resonant crowd
  acceleration, comfort limits, lateral synchronisation risk,
  and tuned mass damper sizing.
- Seismic response screening: spectral acceleration by period
  and soil, base shear, displacement demand, ductility, seat
  width against unseating, and isolation period.

### Changed

- In-service row lookup, attention summaries, and renewal
  programme summaries are shared across component registers.
- Component reading writes and lifecycle moves route through a
  shared register spec, so table and audit vocabulary are
  stated once per register.

### Fixed

- Audited updates that match no row now refuse instead of
  writing an audit entry for a change that never happened.
- Budget allocation sizes its exact program by candidate cost
  and refuses scopes too large for it, instead of allocating
  a table proportional to the typed budget.
- Import row failures re-label only domain refusals;
  programming errors propagate unwrapped.

## [0.5.0] - 2026-12-27

### Added

- Fatigue detail register with S-N remaining life, Miner damage,
  crack-growth projection, and shortest-fuse attention ranking.
- Quality checks for component registers that have never been
  measured or whose newest reading has gone stale.
- Cathodic protection register with potential readings judged
  against the -850 mV protection criterion, overprotection
  detection, current density, and anode renewal costed by due
  year; included in component attention and quality checks.
- Seismic device register for dampers and restrainers with
  displacement and force utilisation against design capacity,
  remaining travel, and worst-first attention.

### Changed

- Structural register commands (barriers, cables, fatigue) moved
  to their own CLI module, and register leaf and forwarding shapes
  are shared across deck and structural groups.

## [0.4.0] - 2026-12-27

### Added

- Deck drainage register with blockage readings and design-storm
  capacity checks.
- Safety barrier register with impact damage, repair, and
  containment checked against traffic exposure.
- Exact budget allocation over draft work orders.
- Guarded lifecycle transitions for every component register:
  retirement is terminal, joint sealing is reversible, and retired
  components leave attention lists and refuse readings.
- Stay-cable register with tension readings, signed drift from
  design tension, broken-wire attention, and fan load by plane.
- Component reading trends: least-squares fit per register with
  projection to the alert threshold.
- Component attention now spans joints, bearings, coatings,
  cables, drainage, and barriers.

### Changed

- Shared register, reading, lifecycle, horizon, and due-date
  spines replace repeated per-module tails; duplication is back
  under its 20 percent ceiling without raising it.

## [0.3.0] - 2026-12-27

### Added

- Expansion joint register with temperature-corrected gap readings
  and closure/over-opening attention states.
- Bearing register with offset readings, design-life replacement
  dates, and a replacement programme costed by due year.
- Protective coating register with film-breakdown readings and a
  recoat programme costed by due year.
- Cross-register component attention summary and combined bearing
  and recoat renewal cashflow.

### Changed

- Risk, health, economics, inspection-cost, renewal, and comparison
  analysis now read through set-based queries instead of per-bridge
  lookups.
- The system health command exits non-zero when degraded, and the
  container health checks run it against the live database.
- Shared audited write, status-transition, unique-register, list,
  and CLI delegation spines replace repeated per-module tails.
- Coverage floor raised to the measured 95 percent.

## [0.2.0] - 2026-12-27

### Added

- Overweight permits checked against the current load rating.
- Element findings per inspection, with amendments and worst list.
- Deterioration forecasting and years-until-severe estimates.
- Inspection programme due list and bulk scheduling.
- Defect/work prioritisation, backlog value, data-quality checks.
- CSV register export and strict bridge import.
- Contractor/inspector performance and bridge cost history.
- Portfolio views by owner, route, age band, and material.
- Budget burn, closure calendar, and due digest planning.
- Maintenance crews with double-booking conflicts.
- Bridge document register with expiry and coverage checks.
- Traffic counts, exposure, growth, and busiest bridges.
- Posted signs with load-rating mismatch checks.
- Bridge risk ranking, replacement value, lifecycle cost.
- Materials stock with guarded movements; scour monitoring.
- Structure JSON import, backup verification, demo seed.
- Audit reporting, health check, metrics, text digest.
- Contractor/bridge work calendars and overlap detection.
- Element renewal candidates and programme cost.
- Side-by-side bridge comparison.
- Inspection cost estimation and programme totals.
- Element condition timeline and bridge element summary.
- Budget and investment outlook against backlog.
- Operations guide, data model, runbook, command reference.
- Docker Compose service with named data volume.

### Changed

- Actor validation moved to the audit choke point; a blank actor
  rolls back the whole mutation.
- Shared state-transition guard and subparsers type alias.

## [0.1.0] - 2026-12-27

### Added

- Bridge register with status transitions and search.
- Spans and elements with cs1-cs4 condition-state quantities.
- Contractors with licence and insurance-expiry assignability checks.
- Inspection scheduling, completion with derived next due dates, and
  overdue reporting.
- Defect reporting and lifecycle transitions.
- Load ratings with nesting rules, current rating, and expiry listing.
- Budgets with committed/spent utilisation aggregated in SQL.
- Work orders with budget-checked approval, contractor assignment,
  completion, and cancellation that reopens linked defects.
- Closures with full-closure overlap conflicts and bridge status sync.
- Network summary, condition shares, bridge health index, audit trail.
- JSON export, schema-validated bridge import, database backup.
- Structured logging, Prometheus metrics, optional Sentry reporting.
