# Security

## Model

Spanmark is a local CLI over a single SQLite file. There is no
network listener, no account system, and no password store.

- The `--actor` value is attribution for the audit trail, not
  authentication. Anyone who can run the CLI against the database
  file can act as any actor. Protect the file with filesystem
  permissions; Spanmark creates the database and backups with mode
  `0600`.
- Every mutation records actor, action, entity, and timestamp in
  `audit_log` inside the same transaction as the change.

## Data handling

- SQL values are always bound parameters. Table and column
  identifiers come only from closed allowlists in `store.py`.
- LIKE search input is escaped so wildcards cannot widen a search.
- Import documents are validated against a JSON schema; unknown
  fields are rejected and a failed row rolls the import back.
- The optional Sentry DSN is read from the `SENTRY_DSN` environment
  variable only. It is never logged, stored, or written to the
  database. Without it, no data leaves the machine.
- Structured logs go to stderr and contain command names and error
  codes, not record contents.

## Reporting

Report suspected vulnerabilities privately to the maintainer listed
in `pyproject.toml`. Please include the version (`spanmark
--version`) and a minimal reproduction against a scratch database.
