"""CLI screening calculations over stated inputs, not stored rows.

Each leaf names the inputs one analytical assessment needs and
forwards them unchanged; the calculations themselves, their
constants, and their alert thresholds live in the domain modules
so the same screening can be run from code or from the shell.
"""

from __future__ import annotations

from spanmark import wind
from spanmark.cli import Subparsers, _group, _leaf, _required_float, forward_calc


def add_calc_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "calc")
    wind_leaf = _leaf(group, "wind", "calc_wind")
    _required_float(
        wind_leaf,
        "--design-wind-speed-m-s",
        "--deck-depth-m",
        "--deck-width-m",
        "--drag-coefficient",
        "--natural-frequency-hz",
        "--mass-per-m-kg",
        "--log-decrement",
        "--critical-flutter-speed-m-s",
    )


forward_calc(
    "calc_wind",
    wind.wind_assessment,
    "design_wind_speed_m_s",
    "deck_depth_m",
    "deck_width_m",
    "drag_coefficient",
    "natural_frequency_hz",
    "mass_per_m_kg",
    "log_decrement",
    "critical_flutter_speed_m_s",
)
