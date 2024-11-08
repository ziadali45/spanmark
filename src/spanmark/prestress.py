"""Prestress losses: what the jacking force becomes in service.

The force at the jack is not the force the concrete keeps.
Friction along the duct, anchorage seating, elastic shortening,
and the slow trio of creep, shrinkage, and relaxation each take
their share, and a tendon checked only at jacking is checked at
the one moment it will never see again. These planning
calculations state their constants plainly and screen a tendon
layout; they do not replace the design model.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import require_finite_range, require_positive

# Strand modulus for seven-wire prestressing strand, in gigapascals.
STRAND_MODULUS_GPA = 195.0
# Duct friction coefficient for strand in corrugated metal duct,
# per radian of angular deviation along the profile.
DUCT_FRICTION_PER_RAD = 0.19
# Wobble coefficient for unintended duct deviation, per metre;
# even a straight tendon is not straight once cast.
WOBBLE_PER_M = 0.005


def friction_force_kn(
    jacking_force_kn: float,
    *,
    distance_m: float,
    angle_change_rad: float,
    friction_per_rad: float = DUCT_FRICTION_PER_RAD,
    wobble_per_m: float = WOBBLE_PER_M,
) -> float:
    """Force remaining at a distance along a curved duct.

    Capstan friction decays the force exponentially with the
    total angular change, and wobble adds a per-metre decay for
    the deviation nobody drew. A straight, short tendon keeps
    nearly all of its jacking force; a long draped one can lose
    a fifth of it before the far anchorage.
    """
    jacking = require_positive(jacking_force_kn, "jacking_force_kn", max_value=100_000.0)
    distance = require_finite_range(distance_m, "distance_m", 0.0, 1_000.0)
    angle = require_finite_range(angle_change_rad, "angle_change_rad", 0.0, 6.3)
    friction = require_finite_range(friction_per_rad, "friction_per_rad", 0.0, 1.0)
    wobble = require_finite_range(wobble_per_m, "wobble_per_m", 0.0, 0.05)
    exponent = friction * angle + wobble * distance
    return round(jacking * math.exp(-exponent), 2)


def friction_loss_pct(
    *,
    distance_m: float,
    angle_change_rad: float,
    friction_per_rad: float = DUCT_FRICTION_PER_RAD,
    wobble_per_m: float = WOBBLE_PER_M,
) -> float:
    """Share of jacking force lost to duct friction, in percent.

    Independent of the force itself, so layouts can be compared
    before strand count is fixed: the percentage is a property
    of the profile and the duct, not of the load.
    """
    remaining = friction_force_kn(
        100.0,
        distance_m=distance_m,
        angle_change_rad=angle_change_rad,
        friction_per_rad=friction_per_rad,
        wobble_per_m=wobble_per_m,
    )
    return round(100.0 - remaining, 2)


def anchorage_slip_loss_mpa(
    *,
    slip_mm: float,
    tendon_length_m: float,
    strand_modulus_gpa: float = STRAND_MODULUS_GPA,
) -> float:
    """Stress lost when wedges seat and the tendon draws in.

    The draw-in is a fixed few millimetres, so its cost is a
    strain: the same seating that barely registers on a long
    external tendon strips a short one of a serious share of
    its stress. Short tendons are seated carefully or not at
    all, and this is the arithmetic that says why.
    """
    slip = require_finite_range(slip_mm, "slip_mm", 0.0, 25.0)
    length = require_positive(tendon_length_m, "tendon_length_m", max_value=1_000.0)
    modulus = require_positive(strand_modulus_gpa, "strand_modulus_gpa", max_value=300.0)
    # Strain is slip over length; modulus in GPa to MPa.
    return round(modulus * slip / length, 2)


def elastic_shortening_loss_mpa(
    *,
    concrete_stress_mpa: float,
    concrete_modulus_gpa: float,
    strand_modulus_gpa: float = STRAND_MODULUS_GPA,
) -> float:
    """Stress lost as the concrete shortens under the prestress.

    The tendon and the concrete strain together, so the loss is
    the concrete stress scaled by the modular ratio. Stiff
    concrete and modest prestress keep it small; early transfer
    onto young concrete is where it bites.
    """
    stress = require_finite_range(concrete_stress_mpa, "concrete_stress_mpa", 0.0, 40.0)
    concrete = require_positive(concrete_modulus_gpa, "concrete_modulus_gpa", max_value=80.0)
    strand = require_positive(strand_modulus_gpa, "strand_modulus_gpa", max_value=300.0)
    return round(stress * strand / concrete, 2)


def creep_loss_mpa(
    *,
    creep_coefficient: float,
    concrete_stress_mpa: float,
    concrete_modulus_gpa: float,
    strand_modulus_gpa: float = STRAND_MODULUS_GPA,
) -> float:
    """Stress lost as loaded concrete creeps over the years.

    Creep strain is the creep coefficient times the elastic
    strain, so the loss is the elastic-shortening loss scaled
    by that coefficient. It is the largest single long-term
    loss on most tendons, and it is why the force a decade on
    is a different number from the force at transfer.
    """
    coefficient = require_finite_range(creep_coefficient, "creep_coefficient", 0.0, 4.0)
    elastic = elastic_shortening_loss_mpa(
        concrete_stress_mpa=concrete_stress_mpa,
        concrete_modulus_gpa=concrete_modulus_gpa,
        strand_modulus_gpa=strand_modulus_gpa,
    )
    return round(coefficient * elastic, 2)


def shrinkage_loss_mpa(
    *,
    shrinkage_microstrain: float,
    strand_modulus_gpa: float = STRAND_MODULUS_GPA,
) -> float:
    """Stress lost as the concrete shrinks around the tendon.

    Shrinkage needs no load; drying alone shortens the member
    and the bonded tendon with it. The loss is the shrinkage
    strain times the strand modulus, independent of how hard
    the tendon was jacked.
    """
    microstrain = require_finite_range(shrinkage_microstrain, "shrinkage_microstrain", 0.0, 1_000.0)
    modulus = require_positive(strand_modulus_gpa, "strand_modulus_gpa", max_value=300.0)
    return round(microstrain * modulus / 1000.0, 2)


def relaxation_loss_mpa(
    *,
    initial_stress_mpa: float,
    relaxation_pct: float,
) -> float:
    """Stress the strand itself gives up at constant strain.

    Low-relaxation strand surrenders a few percent of its stress
    over the design life, more when jacked close to its proof
    strength. The percentage is stated by the caller from the
    strand class and stress ratio; this applies it.
    """
    stress = require_positive(initial_stress_mpa, "initial_stress_mpa", max_value=2_000.0)
    pct = require_finite_range(relaxation_pct, "relaxation_pct", 0.0, 20.0)
    return round(stress * pct / 100.0, 2)


# Total loss above this share of jacking stress means the layout,
# not the strand count, is the problem: shorten, straighten, or
# stress from both ends before adding steel.
TOTAL_LOSS_ALERT_PCT = 30.0


def prestress_assessment(
    *,
    jacking_stress_mpa: float,
    distance_m: float,
    angle_change_rad: float,
    slip_mm: float,
    concrete_stress_mpa: float,
    concrete_modulus_gpa: float,
    creep_coefficient: float,
    shrinkage_microstrain: float,
    relaxation_pct: float,
) -> dict[str, Any]:
    """The full loss ledger for one tendon, jacking to service.

    Immediate losses (friction, seating, elastic shortening)
    are separated from time losses (creep, shrinkage,
    relaxation) because they are verified differently: the
    first group at the jack, the second only by the years.
    The effective stress that remains is what crack control and
    decompression checks should be run on.
    """
    jacking = require_positive(jacking_stress_mpa, "jacking_stress_mpa", max_value=2_000.0)
    friction = (
        jacking
        * friction_loss_pct(distance_m=distance_m, angle_change_rad=angle_change_rad)
        / 100.0
    )
    slip = anchorage_slip_loss_mpa(slip_mm=slip_mm, tendon_length_m=distance_m)
    elastic = elastic_shortening_loss_mpa(
        concrete_stress_mpa=concrete_stress_mpa, concrete_modulus_gpa=concrete_modulus_gpa
    )
    creep = creep_loss_mpa(
        creep_coefficient=creep_coefficient,
        concrete_stress_mpa=concrete_stress_mpa,
        concrete_modulus_gpa=concrete_modulus_gpa,
    )
    shrinkage = shrinkage_loss_mpa(shrinkage_microstrain=shrinkage_microstrain)
    relaxation = relaxation_loss_mpa(initial_stress_mpa=jacking, relaxation_pct=relaxation_pct)
    immediate = friction + slip + elastic
    time_loss = creep + shrinkage + relaxation
    total = immediate + time_loss
    total_pct = total / jacking * 100.0
    return {
        "jacking_stress_mpa": jacking,
        "friction_loss_mpa": round(friction, 2),
        "anchorage_slip_loss_mpa": slip,
        "elastic_shortening_loss_mpa": elastic,
        "immediate_loss_mpa": round(immediate, 2),
        "creep_loss_mpa": creep,
        "shrinkage_loss_mpa": shrinkage,
        "relaxation_loss_mpa": relaxation,
        "time_loss_mpa": round(time_loss, 2),
        "total_loss_mpa": round(total, 2),
        "total_loss_pct": round(total_pct, 2),
        "effective_stress_mpa": round(jacking - total, 2),
        "state": "losses_excessive" if total_pct > TOTAL_LOSS_ALERT_PCT else "acceptable",
    }
