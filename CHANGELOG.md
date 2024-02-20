# Changelog

All notable changes to Spanmark are documented here. The format is
based on Keep a Changelog, and versions follow semantic versioning.

## [Unreleased]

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
