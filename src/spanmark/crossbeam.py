"""Pier crossbeams: caps that collect girder reactions.

Crossbeams span between columns carrying bearing
reactions in bending and shear. Bearing layout,
overhang, and torsional eccentricity decide depth
and reinforcement.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_positive_fields


def crossbeam_moment(
    *,
    bearing_reactions_kn: list[float],
    bearing_positions_m: list[float],
    column_positions_m: list[float],
) -> dict[str, Any]:
    """Maximum sagging moment from bearing reactions on a cap.

    Reactions between columns bend the cap one way,
    overhang bearings the other. The peak absolute
    moment at bearing and column points sizes depth.
    """
    from spanmark.errors import ValidationError

    if len(bearing_reactions_kn) != len(bearing_positions_m) or not bearing_reactions_kn:
        raise ValidationError("reactions and positions must pair up")
    if len(column_positions_m) < 2:
        raise ValidationError("at least two columns are required")
    total_reaction = sum(bearing_reactions_kn)
    left_column, right_column = min(column_positions_m), max(column_positions_m)
    span = right_column - left_column
    require_positive_fields(column_span_m=span)
    moment_about_left = sum(
        reaction * (position - left_column)
        for reaction, position in zip(bearing_reactions_kn, bearing_positions_m, strict=True)
    )
    right_support = moment_about_left / span
    left_support = total_reaction - right_support
    moments: list[float] = []
    for point in sorted(bearing_positions_m + column_positions_m):
        moment = 0.0
        if point > left_column:
            moment += left_support * (point - left_column)
        if point > right_column:
            moment += right_support * (point - right_column)
        for reaction, position in zip(bearing_reactions_kn, bearing_positions_m, strict=True):
            if point > position:
                moment -= reaction * (point - position)
        moments.append(moment)
    peak = max(moments, key=abs)
    return {
        "state": "crossbeam_moment_computed",
        "left_column_reaction_kn": round(left_support, 4),
        "right_column_reaction_kn": round(right_support, 4),
        "peak_moment_knm": round(peak, 4),
    }
