# Changelog

All notable changes to Spanmark are documented here. The format is
based on Keep a Changelog, and versions follow semantic versioning.

## [Unreleased]

## [0.2.0] - 2024-12-27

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

## [0.1.0] - 2024-12-27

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
