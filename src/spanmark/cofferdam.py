"""Cofferdams holding the river out of a pier excavation.

Sheet piles buy a dry hole only while seepage under the
toe stays slower than the soil can carry: exit gradient
approaching the critical gradient boils the excavation
floor, and pump inflow beyond capacity floods the work
that the dam was built to protect. Screening gradient,
inflow, and toe embedment names which defence is thin.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import (
    GRAVITY_M_S2,
    first_failure_state,
    require_finite_range,
    require_positive,
)

# Factor against piping below this leaves no room for the
# soil variability a single borehole never sampled.
PIPING_FACTOR_LIMIT = 1.5


def critical_gradient(*, saturated_unit_weight_kn_m3: float) -> float:
    """Exit gradient at which soil weight balances uplift.

    Submerged unit weight over water unit weight: near
    unity for most sands, which is why a metre of head
    across a metre of soil path is already dangerous.
    """
    saturated = require_positive(
        saturated_unit_weight_kn_m3, "saturated_unit_weight_kn_m3", max_value=30.0
    )
    water = GRAVITY_M_S2
    if saturated <= water:
        raise ValidationError("saturated_unit_weight_kn_m3 must exceed water unit weight")
    return round((saturated - water) / water, 4)


def seepage_inflow_l_s(
    *, permeability_m_s: float, head_difference_m: float, flow_area_m2: float, path_length_m: float
) -> float:
    """Darcy inflow through the soil path under the toe.

    Permeability spans orders of magnitude between silt
    and gravel, so this number is only as honest as the
    pumping test behind the stated coefficient.
    """
    permeability = require_positive(permeability_m_s, "permeability_m_s", max_value=1.0)
    head = require_positive(head_difference_m, "head_difference_m", max_value=100.0)
    area = require_positive(flow_area_m2, "flow_area_m2", max_value=1_000_000.0)
    path = require_positive(path_length_m, "path_length_m", max_value=1_000.0)
    return round(permeability * head / path * area * 1_000.0, 4)


def cofferdam_assessment(
    *,
    head_difference_m: float,
    toe_embedment_m: float,
    saturated_unit_weight_kn_m3: float,
    permeability_m_s: float,
    flow_area_m2: float,
    pump_capacity_l_s: float,
    excavation_depth_m: float,
) -> dict[str, Any]:
    """Screen piping, inflow, and embedment for one stage.

    The seepage path is twice the toe embedment, down one
    side and up the other; exit gradient is the remaining
    head spent over the last embedment length.
    """
    head = require_positive(head_difference_m, "head_difference_m", max_value=100.0)
    embedment = require_positive(toe_embedment_m, "toe_embedment_m", max_value=100.0)
    pumps = require_positive(pump_capacity_l_s, "pump_capacity_l_s", max_value=100_000.0)
    depth = require_positive(excavation_depth_m, "excavation_depth_m", max_value=100.0)
    critical = critical_gradient(saturated_unit_weight_kn_m3=saturated_unit_weight_kn_m3)
    exit_gradient = head / (2.0 * embedment)
    piping_factor = critical / exit_gradient
    inflow = seepage_inflow_l_s(
        permeability_m_s=permeability_m_s,
        head_difference_m=head,
        flow_area_m2=flow_area_m2,
        path_length_m=2.0 * embedment,
    )
    state = first_failure_state(
        (piping_factor < PIPING_FACTOR_LIMIT, "piping_risk"),
        (inflow > pumps, "pump_capacity_exceeded"),
        (embedment < depth / 2.0, "toe_embedment_low"),
        ok_state="acceptable",
    )
    return {
        "critical_gradient": critical,
        "exit_gradient": round(exit_gradient, 4),
        "piping_factor": round(piping_factor, 3),
        "seepage_inflow_l_s": inflow,
        "state": state,
    }


def dewatering_assessment(
    *,
    inflow_l_s: float,
    pump_capacity_l_s: float,
    standby_capacity_l_s: float,
    flood_rise_m_per_hour: float,
    freeboard_m: float,
    response_hours: float,
) -> dict[str, Any]:
    """Screen dewatering resilience inside the cofferdam.

    Pumps fail and rivers rise faster than crews
    mobilise; standby capacity must carry inflow alone,
    and freeboard must outlast the response time at
    the forecast rise rate.
    """
    inflow = require_positive(inflow_l_s, "inflow_l_s", max_value=100_000.0)
    pumps = require_positive(pump_capacity_l_s, "pump_capacity_l_s", max_value=100_000.0)
    standby = require_finite_range(standby_capacity_l_s, "standby_capacity_l_s", 0.0, 100_000.0)
    rise = require_finite_range(flood_rise_m_per_hour, "flood_rise_m_per_hour", 0.0, 10.0)
    freeboard = require_positive(freeboard_m, "freeboard_m", max_value=30.0)
    response = require_positive(response_hours, "response_hours", max_value=168.0)
    hours_to_overtop = freeboard / rise if rise > 0 else 999.0
    state = first_failure_state(
        (inflow > pumps, "pump_capacity_exceeded"),
        (standby < inflow, "standby_capacity_insufficient"),
        (hours_to_overtop < response, "flood_outruns_response"),
        ok_state="acceptable",
    )
    return {"hours_to_overtop": round(hours_to_overtop, 4), "state": state}
