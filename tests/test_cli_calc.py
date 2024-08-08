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


def test_calc_thermal_joint_travel(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    code = _calc(
        db,
        "thermal",
        "--material",
        "steel",
        "--length-m",
        "120",
        "--min-temperature-c",
        "-10",
        "--max-temperature-c",
        "35",
        "--installed-at-c",
        "15",
        "--joint-capacity-mm",
        "80",
        "--gradient-c",
        "10",
        "--elastic-modulus-gpa",
        "200",
    )
    assert code == 0
    answer = json.loads(capsys.readouterr().out)
    # 12e-6 per degree over 120 m and a 45-degree swing is 64.8 mm.
    assert answer["movement_range_mm"] == pytest.approx(64.8)
    assert answer["state"] == "acceptable"
