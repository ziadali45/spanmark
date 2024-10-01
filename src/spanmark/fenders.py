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

from spanmark.errors import ValidationError
from spanmark.registers import (
    RegisterSpec,
    assessed_attention,
    assessed_identity,
    component_values,
    in_service_row,
    latest_reading_sql,
    reading_values,
    record_reading,
    transition_register,
)
from spanmark.store import Store
from spanmark.validation import require_choice, require_finite_range, require_positive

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
_SPEC = RegisterSpec("fenders", "fender_readings", "fender", "fender")


def register_fender(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    location: str,
    fender_type: str,
    rated_energy_kj: float,
    rated_reaction_kn: float,
    rated_deflection_mm: float,
    design_vessel_tonnes: float,
    installed_on: str,
    condition: int,
) -> dict[str, Any]:
    values = component_values(
        bridge_id,
        code,
        condition,
        location,
        installed_on,
        fender_type=require_choice(fender_type, "fender_type", FENDER_TYPES),
        rated_energy_kj=require_positive(rated_energy_kj, "rated_energy_kj", max_value=100_000.0),
        rated_reaction_kn=require_positive(
            rated_reaction_kn, "rated_reaction_kn", max_value=100_000.0
        ),
        rated_deflection_mm=require_positive(
            rated_deflection_mm, "rated_deflection_mm", max_value=5_000.0
        ),
        design_vessel_tonnes=require_positive(
            design_vessel_tonnes, "design_vessel_tonnes", max_value=1_000_000.0
        ),
    )
    return store.create_on_bridge("fenders", values, actor, "fender", label="fender")


def record_deflection(
    store: Store,
    *,
    actor: str,
    fender_id: int,
    measured_on: str,
    deflection_mm: float,
    permanent_set_mm: float,
    panel_damage_pct: float,
    measured_by: str,
) -> dict[str, Any]:
    deflection = require_finite_range(deflection_mm, "deflection_mm", 0.0, 5_000.0)
    values = reading_values(
        "fender_id",
        fender_id,
        measured_on,
        measured_by,
        deflection_mm=deflection,
        permanent_set_mm=require_finite_range(permanent_set_mm, "permanent_set_mm", 0.0, 5_000.0),
        panel_damage_pct=require_finite_range(panel_damage_pct, "panel_damage_pct", 0.0, 100.0),
    )
    detail = f"fender {fender_id} deflected {deflection:g} mm"
    return record_reading(store, _SPEC, fender_id, values, actor, detail)


def list_fenders(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("fenders", bridge_id)


def transition_fender(store: Store, *, actor: str, fender_id: int, status: str) -> dict[str, Any]:
    """Retire a fender as replaced or removed; no return.

    A replacement unit carries its own rating plate and rubber
    age; the old unit's permanent-set history must not be read
    as the new unit's condition.
    """
    return transition_register(store, _SPEC, fender_id, actor, status)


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
    eccentricity = require_finite_range(eccentricity_factor, "eccentricity_factor", 0.0, 1.0)
    added_mass = require_finite_range(added_mass_factor, "added_mass_factor", 1.0, 2.5)
    softness = require_finite_range(softness_factor, "softness_factor", 0.0, 1.0)
    return round(0.5 * tonnes * velocity**2 * eccentricity * added_mass * softness, 2)


_LATEST_DEFLECTION_SQL = latest_reading_sql(
    _SPEC, "fender_id", ("deflection_mm", "permanent_set_mm", "panel_damage_pct")
)


def _assess(row: dict[str, Any]) -> dict[str, Any]:
    rated_deflection = float(row["rated_deflection_mm"])
    deflection = row["deflection_mm"]
    if deflection is None:
        state = "no_reading"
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
        if utilisation > 1.0:
            state = "over_deflected"
        elif permanent_set > PERMANENT_SET_ALERT * rated_deflection:
            state = "permanent_set_alert"
        elif panel_damage > PANEL_DAMAGE_ALERT_PCT:
            state = "panel_damage_alert"
        elif utilisation > HIGH_UTILISATION:
            state = "high_utilisation"
        else:
            state = "sound"
    assessed = assessed_identity(row, "fender_id", "fender_type")
    assessed.update(
        {
            "location": row["location"],
            "rated_energy_kj": float(row["rated_energy_kj"]),
            "rated_reaction_kn": float(row["rated_reaction_kn"]),
            "rated_deflection_mm": rated_deflection,
            "design_vessel_tonnes": float(row["design_vessel_tonnes"]),
            "deflection_mm": float(deflection) if deflection is not None else None,
            "utilisation": round(utilisation, 3) if utilisation is not None else None,
            "estimated_reaction_kn": round(reaction, 1) if reaction is not None else None,
            "absorbed_energy_kj": round(absorbed, 1) if absorbed is not None else None,
            "permanent_set_mm": permanent_set,
            "panel_damage_pct": panel_damage,
            "reading_on": row["reading_on"],
            "state": state,
        }
    )
    return assessed


def fender_assessment(store: Store, fender_id: int) -> dict[str, Any]:
    row = in_service_row(store, "fenders", fender_id, _LATEST_DEFLECTION_SQL, "fender")
    return _assess(row)


def fender_attention(store: Store) -> dict[str, Any]:
    """Fenders past their rating shares, most utilised first."""
    return assessed_attention(
        store.fetch_all(_LATEST_DEFLECTION_SQL, (None, None)),
        assess=_assess,
        checked_key="fenders_checked",
        healthy_states=("sound", "no_reading"),
        sort_key=lambda row: (-float(row["utilisation"] or 0.0), int(row["fender_id"])),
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
    if vessel_class not in ABNORMAL_FACTOR:
        raise ValidationError(f"vessel_class must be one of: {', '.join(ABNORMAL_FACTOR)}")
    normal = berthing_energy_kj(
        vessel_tonnes=vessel_tonnes,
        approach_velocity_m_s=approach_velocity_m_s,
        eccentricity_factor=eccentricity_factor,
        added_mass_factor=added_mass_factor,
        softness_factor=softness_factor,
    )
    factor = ABNORMAL_FACTOR[vessel_class]
    return {
        "normal_energy_kj": normal,
        "abnormal_factor": factor,
        "design_energy_kj": round(normal * factor, 2),
    }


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
