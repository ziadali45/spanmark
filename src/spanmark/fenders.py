"""Marine fenders protecting piers from vessel berthing.

A fender is a spring the pier hides behind: the vessel's berthing
energy must be absorbed as rubber deflection before the reaction
reaches the concrete, and both numbers are rated at one stated
deflection. Each fender therefore carries its rated energy,
reaction, and deflection together, plus the vessel size it was
chosen for, so an inspection reading can be judged as a share of
the rating rather than as millimetres in isolation.
"""

from __future__ import annotations

from typing import Any

from spanmark import registers
from spanmark.store import Store
from spanmark.validation import (
    require_choice,
    require_finite_range,
    require_positive,
    require_share,
    verdict_result,
)

FENDER_TYPES = ("cone", "cell", "arch", "cylindrical", "pneumatic", "foam_filled")
# Deflection beyond this share of the rating leaves too little
# travel for the next berthing arriving faster than planned.
HIGH_UTILISATION = 0.85
# Permanent set beyond this share of rated deflection means the
# rubber no longer returns to shape and its rating is fiction.
PERMANENT_SET_ALERT = 0.10
# Frontal panel damage beyond this share concentrates hull
# pressure on the remaining panel and the rubber behind it.
PANEL_DAMAGE_ALERT_PCT = 20.0
_SPEC = registers.RegisterSpec("fenders", "fender_readings", "fender")


register_fender = registers.component_register(
    _SPEC,
    (
        ("fender_type", registers.choice_field(FENDER_TYPES)),
        ("rated_energy_kj", registers.positive_field(100_000.0)),
        ("rated_reaction_kn", registers.positive_field(100_000.0)),
        ("rated_deflection_mm", registers.positive_field(5_000.0)),
        ("design_vessel_tonnes", registers.positive_field(1_000_000.0)),
    ),
)

record_deflection = registers.reading_recorder(
    _SPEC,
    "fender_id",
    (
        ("deflection_mm", registers.finite_field(0.0, 5_000.0)),
        ("permanent_set_mm", registers.finite_field(0.0, 5_000.0)),
        ("panel_damage_pct", registers.finite_field(0.0, 100.0)),
    ),
    lambda fid, values: f"fender {fid} deflected {values['deflection_mm']:g} mm",
)


# A replacement fender carries its own rating plate; the old
# unit's permanent-set history is not the new unit's condition.
list_fenders, transition_fender = registers.list_and_transition(_SPEC, "fender_id")


def berthing_energy_kj(
    *,
    vessel_tonnes: float,
    approach_velocity_m_s: float,
    eccentricity_factor: float,
    added_mass_factor: float,
    softness_factor: float,
) -> float:
    """Kinetic energy a berthing vessel hands to the fender system.

    Half mass times velocity squared, reduced by eccentric
    contact and soft fendering, increased by the water the hull
    drags with it. Velocity dominates: doubling the approach
    speed quadruples what the rubber must absorb, which is why
    berthing speed limits protect piers more than fender size.
    """
    tonnes = require_positive(vessel_tonnes, "vessel_tonnes", max_value=1_000_000.0)
    velocity = require_finite_range(approach_velocity_m_s, "approach_velocity_m_s", 0.0, 5.0)
    eccentricity = require_share(eccentricity_factor, "eccentricity_factor")
    added_mass = require_finite_range(added_mass_factor, "added_mass_factor", 1.0, 2.5)
    softness = require_share(softness_factor, "softness_factor")
    return round(0.5 * tonnes * velocity**2 * eccentricity * added_mass * softness, 2)


_LATEST_DEFLECTION_SQL = registers.latest_reading_sql(
    _SPEC, "fender_id", ("deflection_mm", "permanent_set_mm", "panel_damage_pct")
)


def _assess(row: dict[str, Any]) -> dict[str, Any]:
    rated_deflection = float(row["rated_deflection_mm"])
    deflection = row["deflection_mm"]
    if deflection is None:
        utilisation = None
        reaction = None
        absorbed = None
        permanent_set = None
        panel_damage = None
    else:
        utilisation = float(deflection) / rated_deflection
        # Rubber stiffens as it compresses, so a linear reaction
        # and square-law energy share are screening estimates,
        # stated as such rather than as the manufacturer's curve.
        reaction = float(row["rated_reaction_kn"]) * utilisation
        absorbed = float(row["rated_energy_kj"]) * utilisation**2
        permanent_set = float(row["permanent_set_mm"])
        panel_damage = float(row["panel_damage_pct"])
    return registers.identity_result(
        row,
        "fender_id",
        "fender_type",
        verdict_result(
            (deflection is None, "no_reading"),
            (utilisation is not None and utilisation > 1.0, "over_deflected"),
            (
                permanent_set is not None
                and permanent_set > PERMANENT_SET_ALERT * rated_deflection,
                "permanent_set_alert",
            ),
            (
                panel_damage is not None and panel_damage > PANEL_DAMAGE_ALERT_PCT,
                "panel_damage_alert",
            ),
            (utilisation is not None and utilisation > HIGH_UTILISATION, "high_utilisation"),
            ok_state="sound",
            location=row["location"],
            rated_energy_kj=float(row["rated_energy_kj"]),
            rated_reaction_kn=float(row["rated_reaction_kn"]),
            rated_deflection_mm=rated_deflection,
            design_vessel_tonnes=float(row["design_vessel_tonnes"]),
            deflection_mm=float(deflection) if deflection is not None else None,
            utilisation=round(utilisation, 3) if utilisation is not None else None,
            estimated_reaction_kn=round(reaction, 1) if reaction is not None else None,
            absorbed_energy_kj=round(absorbed, 1) if absorbed is not None else None,
            permanent_set_mm=permanent_set,
            panel_damage_pct=panel_damage,
            reading_on=row["reading_on"],
        ),
    )


def fender_assessment(store: Store, fender_id: int) -> dict[str, Any]:
    row = registers.in_service_row(store, "fenders", fender_id, _LATEST_DEFLECTION_SQL, "fender")
    return _assess(row)


def fender_attention(store: Store) -> dict[str, Any]:
    """Fenders past their rating shares, most utilised first."""
    return registers.attention_by_severity(
        store,
        _LATEST_DEFLECTION_SQL,
        _assess,
        checked_key="fenders_checked",
        healthy_states=("sound", "no_reading"),
        severity_key="utilisation",
        id_key="fender_id",
    )


# Abnormal berthing factor: design energy is normal berthing
# energy scaled for the approach that goes wrong, by vessel
# size and exposure. Screening values, stated plainly.
ABNORMAL_FACTOR = {"small": 1.25, "medium": 1.5, "large": 2.0}


def design_berthing_energy_kj(
    *,
    vessel_tonnes: float,
    approach_velocity_m_s: float,
    eccentricity_factor: float,
    added_mass_factor: float,
    softness_factor: float,
    vessel_class: str,
) -> dict[str, Any]:
    """Normal and abnormal berthing energy for fender selection.

    Fenders are chosen on abnormal energy, not the textbook
    approach: the factor covers the gust, the current, and the
    master having a bad day, and it grows with vessel size
    because the consequences do.
    """
    require_choice(vessel_class, "vessel_class", ABNORMAL_FACTOR)
    normal = berthing_energy_kj(
        vessel_tonnes=vessel_tonnes,
        approach_velocity_m_s=approach_velocity_m_s,
        eccentricity_factor=eccentricity_factor,
        added_mass_factor=added_mass_factor,
        softness_factor=softness_factor,
    )
    factor = ABNORMAL_FACTOR[vessel_class]
    return verdict_result(
        ok_state="design_energy_for_fender_selection",
        normal_energy_kj=normal,
        abnormal_factor=factor,
        design_energy_kj=round(normal * factor, 2),
    )


def fenders_required(*, design_energy_kj: float, rated_energy_kj: float) -> int:
    """Fenders that must share one berthing to absorb its energy.

    Energy divides between fenders only when the hull contacts
    them together; the count is a floor, and spacing that
    guarantees shared contact is a layout question this
    arithmetic cannot answer.
    """
    design = require_positive(design_energy_kj, "design_energy_kj", max_value=1_000_000.0)
    rated = require_positive(rated_energy_kj, "rated_energy_kj", max_value=100_000.0)
    count = int(design / rated)
    return count + 1 if design > count * rated else max(count, 1)
