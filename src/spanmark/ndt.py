"""Non-destructive testing screens: half-cell, resistivity, cover.

Corrosion of embedded steel announces itself electrically long
before it spalls the cover. A half-cell survey maps the
potential of the reinforcement against a reference electrode;
very negative readings mark where the passive film has broken
down and active corrosion is probable. Concrete resistivity
says how fast that corrosion can run once it starts, because
the corrosion cell needs an ionic path through the pore water.
Cover depth says how long chlorides took to arrive and how
much concrete still protects the bar. Read together, the three
surveys separate steel that is merely at risk from steel that
is actively losing section, which is the difference between
monitoring a deck and programming its repair.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    require_share,
    state_result,
)

# Half-cell potential bands against copper/copper-sulfate, in
# millivolts: above the first, corrosion is unlikely; below
# the second, it is more likely than not underway.
POTENTIAL_UNLIKELY_MV = -200.0
POTENTIAL_PROBABLE_MV = -350.0
# Resistivity bands in kilohm-centimetres: dry, resistive
# concrete starves the corrosion cell; wet, conductive
# concrete lets it run at whatever rate oxygen allows.
RESISTIVITY_SLOW_KOHM_CM = 20.0
RESISTIVITY_FAST_KOHM_CM = 10.0


def half_cell_assessment(
    *,
    potential_mv: float,
    active_area_share: float,
    resistivity_kohm_cm: float,
) -> dict[str, Any]:
    """Screen a half-cell survey point with its resistivity.

    Potential alone overstates danger in dry concrete, where
    steel can sit at a negative potential with no ionic path
    to corrode through, and understates it in wet concrete
    where even a middling potential drives section loss. The
    active area share says whether the reading is a local
    anode worth patching or a deck-wide condition that patch
    repairs will only chase around the slab.
    """
    potential = require_finite_range(potential_mv, "potential_mv", -1_000.0, 500.0)
    active_share = require_share(active_area_share, "active_area_share")
    resistivity = require_positive(resistivity_kohm_cm, "resistivity_kohm_cm", max_value=1_000.0)
    state = first_failure_state(
        (
            potential < POTENTIAL_PROBABLE_MV and resistivity < RESISTIVITY_FAST_KOHM_CM,
            "active_corrosion_fast",
        ),
        (potential < POTENTIAL_PROBABLE_MV and active_share > 0.4, "widespread_active_corrosion"),
        (potential < POTENTIAL_PROBABLE_MV, "active_corrosion_probable"),
        (potential < POTENTIAL_UNLIKELY_MV, "corrosion_uncertain"),
        ok_state="passive_steel_likely",
    )
    return state_result(
        state,
        potential_mv=potential,
        active_area_share=active_share,
        resistivity_kohm_cm=resistivity,
        corrosion_rate_band=(
            "fast"
            if resistivity < RESISTIVITY_FAST_KOHM_CM
            else "slow"
            if resistivity > RESISTIVITY_SLOW_KOHM_CM
            else "moderate"
        ),
    )
