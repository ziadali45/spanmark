"""Measure duplicated lines and repeated blocks; fail above a ceiling.

The ceiling ratchets down only: lowering it is a deliberate commit,
raising it to make a red gate green is not allowed.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

CEILING_PCT = 18.85
BLOCK = 6


TRIVIAL = frozenset({"(", ")", "[", "]", "{", "}", "},", "),", "],", "else:", "try:"})


def normalised_lines(root: Path) -> list[str]:
    """Substantive lines only.

    Brackets, imports, and very short structural lines repeat in any
    codebase and say nothing about copied logic, so the filtered
    measure excludes them; the raw count is still printed by callers
    that want it.
    """
    lines: list[str] = []
    for path in sorted(root.rglob("*.py")):
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or line in TRIVIAL:
                continue
            if line.startswith(("import ", "from ")) or len(line) < 12:
                continue
            lines.append(line)
    return lines


def measure(roots: list[Path]) -> tuple[int, float, int]:
    lines: list[str] = []
    for root in roots:
        lines.extend(normalised_lines(root))
    total = len(lines)
    counts = Counter(lines)
    duplicated = sum(count - 1 for count in counts.values() if count > 1)
    pct = round(100.0 * duplicated / total, 2) if total else 0.0
    blocks: Counter[tuple[str, ...]] = Counter(
        tuple(lines[index : index + BLOCK]) for index in range(max(0, total - BLOCK + 1))
    )
    repeated_blocks = sum(1 for count in blocks.values() if count > 1)
    return total, pct, repeated_blocks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", nargs="+", type=Path)
    parser.add_argument("--ceiling", type=float, default=CEILING_PCT)
    args = parser.parse_args(argv)
    total, pct, blocks = measure(args.roots)
    print(f"lines={total} duplicate_line_pct={pct} repeated_{BLOCK}_line_blocks={blocks}")
    print(f"ceiling_pct={args.ceiling}")
    if pct > args.ceiling:
        print("duplication above ceiling", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
