"""Abnormal-load crossings: dynamics and axle groups."""

from __future__ import annotations

import pytest

from spanmark import overload
from spanmark.errors import ValidationError


def test_dynamic_allowance_grows_with_speed() -> None:
    assert overload.dynamic_allowance(0.0) == 1.05
    assert overload.dynamic_allowance(40.0) == pytest.approx(1.19)
    assert overload.dynamic_allowance(80.0) == 1.33
    assert overload.dynamic_allowance(120.0) == 1.33


def test_axle_group_that_fits_counts_every_axle() -> None:
    assert overload.axle_group_load_kn([100.0, 120.0, 120.0], spacing_m=1.4, span_m=20.0) == 340.0


def test_axle_group_wider_than_span_counts_worst_window() -> None:
    # Five axles 4 m apart on a 9 m span: three fit at once,
    # and the heaviest three are the middle trio.
    loads = [80.0, 120.0, 140.0, 120.0, 80.0]
    assert overload.axle_group_load_kn(loads, spacing_m=4.0, span_m=9.0) == 380.0


def test_girder_share_lever_rule() -> None:
    assert overload.girder_share(0.0, 3.0) == 0.5
    assert overload.girder_share(0.75, 3.0) == 0.75
    assert overload.girder_share(3.0, 3.0) == 1.0


def test_crossing_assessment_combines_factors() -> None:
    result = overload.crossing_assessment(
        axle_loads_kn=[100.0, 120.0, 120.0],
        axle_spacing_m=1.4,
        span_m=20.0,
        speed_kmh=0.0,
        eccentricity_m=0.0,
        girder_spacing_m=3.0,
        girder_capacity_kn=200.0,
    )
    # 340 kN group, 1.05 dynamic, half to one girder: 178.5 kN.
    assert result["girder_demand_kn"] == 178.5
    assert result["utilisation"] == pytest.approx(0.8925)
    assert result["state"] == "permit"
    refused = overload.crossing_assessment(
        axle_loads_kn=[100.0, 120.0, 120.0],
        axle_spacing_m=1.4,
        span_m=20.0,
        speed_kmh=80.0,
        eccentricity_m=1.5,
        girder_spacing_m=3.0,
        girder_capacity_kn=200.0,
    )
    assert refused["state"] == "refuse"


def test_permit_conditions_follow_the_factors() -> None:
    assert overload.permit_conditions(speed_kmh=5.0, eccentricity_m=0.0, utilisation=0.5) == []
    assert overload.permit_conditions(speed_kmh=40.0, eccentricity_m=1.0, utilisation=0.95) == [
        "crawl_speed_10_kmh",
        "marked_centreline_wheel_path",
        "no_other_traffic_on_span",
        "escort_vehicle_required",
    ]
    assert overload.permit_conditions(speed_kmh=5.0, eccentricity_m=0.0, utilisation=1.2) == [
        "refuse_crossing"
    ]


def test_axle_group_needs_axles() -> None:
    with pytest.raises(ValidationError, match="axle_loads_kn must be between 1 and 100"):
        overload.axle_group_load_kn([], spacing_m=1.4, span_m=20.0)
