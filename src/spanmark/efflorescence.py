"""Salt efflorescence blooming on concrete faces.

White carbonate crust is a moisture diary: water moves through
the concrete, dissolves salts, and leaves them at the face as
it evaporates. Washing resets the crust but not the leak, so
the useful numbers are how much salt sits on the face, how
fast it returns after washing, and whether the moisture
feeding it is still active.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_count,
    require_positive,
    require_share,
    state_result,
)

# Bulk density of the porous carbonate crust, kg/m3; far below
# solid calcite because the bloom is mostly air.
CRUST_DENSITY_KG_M3 = 900.0
# Deposit load at which the crust reads as a maintenance
# defect rather than cosmetic staining, grams per square metre.
VISIBLE_LOAD_G_M2 = 25.0
# Wall moisture above this share of saturation keeps salts
# moving; below it the bloom is a relic of a past leak.
ACTIVE_MOISTURE_SHARE = 0.65


def deposit_load_g_m2(*, coverage_share: float, crust_thickness_mm: float) -> float:
    """Salt mass per square metre of face, coverage included.

    A thin crust over the whole pier and a thick crust on one
    streak can carry the same salt; load, not thickness alone,
    is what washing has to remove.
    """
    coverage = require_share(coverage_share, "coverage_share")
    thickness = require_positive(crust_thickness_mm, "crust_thickness_mm", max_value=50.0)
    return round(coverage * thickness / 1000.0 * CRUST_DENSITY_KG_M3 * 1000.0, 2)


def days_to_visible(*, regrowth_g_m2_day: float) -> float:
    """Days after washing until the bloom is visible again.

    Recurrence speed separates a live leak from residue: a
    face that whites over in a fortnight is being fed, one
    that takes a season is drying out.
    """
    rate = require_positive(regrowth_g_m2_day, "regrowth_g_m2_day", max_value=100.0)
    return round(VISIBLE_LOAD_G_M2 / rate, 2)


def wash_water_litres(*, face_area_m2: float, passes: int) -> float:
    """Low-pressure wash water for the stated passes over a face.

    Each pass wets the crust to dissolve it without driving
    water into the concrete; high pressure would push the
    salts deeper and restart the cycle.
    """
    area = require_positive(face_area_m2, "face_area_m2", max_value=100_000.0)
    counted = require_count(passes, "passes", max_count=10)
    return round(area * counted * 0.8, 2)


def efflorescence_assessment(
    *,
    face_area_m2: float,
    coverage_share: float,
    crust_thickness_mm: float,
    moisture_share: float,
    regrowth_g_m2_day: float,
) -> dict[str, Any]:
    """Judge a bloomed face: find the leak, wash, or monitor.

    Active moisture outranks the crust itself, because washing
    a fed face only schedules the next bloom; a heavy relic
    crust earns a wash, and a light one is left to weather.
    """
    area = require_positive(face_area_m2, "face_area_m2", max_value=100_000.0)
    moisture = require_share(moisture_share, "moisture_share")
    load = deposit_load_g_m2(coverage_share=coverage_share, crust_thickness_mm=crust_thickness_mm)
    recurrence = days_to_visible(regrowth_g_m2_day=regrowth_g_m2_day)
    verdict = first_failure_state(
        (
            moisture >= ACTIVE_MOISTURE_SHARE and recurrence < 30.0,
            "active_leak_find_source_before_washing",
        ),
        (load >= VISIBLE_LOAD_G_M2, "wash_and_monitor_recurrence"),
        (moisture >= ACTIVE_MOISTURE_SHARE, "moisture_active_watch_face"),
        ok_state="cosmetic_relic_leave_to_weather",
    )
    return state_result(
        verdict,
        deposit_load_g_m2=load,
        salt_mass_kg=round(load * area / 1000.0, 3),
        days_to_visible=recurrence,
        wash_water_litres=wash_water_litres(face_area_m2=area, passes=2),
    )
