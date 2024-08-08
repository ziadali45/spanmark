"""Screening calculations through the CLI: flags in, verdict out."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from spanmark.cli import main


def _calc(db: Path, *argv: str) -> int:
    return main(["--db", str(db), "--json", "calc", *argv])


def test_calc_wind_acceptable_deck(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    code = _calc(
        db,
        "wind",
        "--design-wind-speed-m-s",
        "25",
        "--deck-depth-m",
        "3",
        "--deck-width-m",
        "12",
        "--drag-coefficient",
        "1.3",
        "--natural-frequency-hz",
        "2",
        "--mass-per-m-kg",
        "20000",
        "--log-decrement",
        "0.05",
        "--critical-flutter-speed-m-s",
        "80",
    )
    assert code == 0
    answer = json.loads(capsys.readouterr().out)
    assert answer["state"] == "acceptable"
    assert answer["flutter_margin"] == pytest.approx(3.2)
    assert answer["lock_in_speed_m_s"] == pytest.approx(40.0)


def test_calc_wind_refuses_impossible_input(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "spanmark.db"
    code = _calc(
        db,
        "wind",
        "--design-wind-speed-m-s",
        "25",
        "--deck-depth-m",
        "-3",
        "--deck-width-m",
        "12",
        "--drag-coefficient",
        "1.3",
        "--natural-frequency-hz",
        "2",
        "--mass-per-m-kg",
        "20000",
        "--log-decrement",
        "0.05",
        "--critical-flutter-speed-m-s",
        "80",
    )
    assert code == 2
    assert "deck_depth_m" in capsys.readouterr().err
