# Contributing

## Setup

```bash
uv sync --extra dev
```

## Checks before every change

```bash
uv run pytest
uv run ruff check src tests tools
uv run ruff format --check src tests tools
uv run mypy src
uv run python tools/check_duplication.py src
```

All five must pass. The duplication ceiling in
`tools/check_duplication.py` ratchets down only.

## Conventions

- One logical change per commit, tree green at every commit.
- Conventional commit prefixes (`feat:`, `fix:`, `refactor:`,
  `test:`, `docs:`, `chore:`).
- Domain rules live in `src/spanmark/<area>.py`; the CLI only parses,
  calls, and formats.
- Invalid input fails loudly with a typed error; never clamp, round,
  or silently skip.
- Money is integer cents. Dates are ISO `YYYY-MM-DD`.
- Every mutation takes a non-blank actor and writes an audit row in
  the same transaction.
- Migrations in `schema.py` are append-only and contiguous.
- Tests assert exact values, error codes, and exit codes; seed through
  domain functions rather than raw inserts where feasible.
- Update `CHANGELOG.md` under Unreleased and the docs in the same
  change when behaviour changes.
