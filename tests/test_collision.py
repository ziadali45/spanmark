"""Vehicle collision: impact energy and containment class."""

from __future__ import annotations

import pytest

from spanmark import collision


def test_impact_energy_lateral_component() -> None:
    # 1500 kg at 72 km/h square on: 0.5*1500*400/1000 = 300 kJ.
    square = collision.impact_energy_kj(vehicle_mass_kg=1500.0, speed_kmh=72.0, angle_deg=90.0)
    assert square == 300.0
    shallow = collision.impact_energy_kj(vehicle_mass_kg=1500.0, speed_kmh=72.0, angle_deg=20.0)
    assert shallow == pytest.approx(35.1, abs=0.2)


def test_required_containment_classes() -> None:
    assert collision.required_containment(50.0) == "N2"
    assert collision.required_containment(200.0) == "H2"
    assert collision.required_containment(700.0) == "H4b"
    assert collision.required_containment(900.0) == "above_H4b"
