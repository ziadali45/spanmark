"""Influence lines: where to place load for worst effect.

Moving loads find their worst position through
influence ordinates. Axle trains placed on the
diagram state maximum moment and shear envelopes
for rating and permit checks.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_positive_fields


@dataclass(frozen=True)
class Axle:
    """One axle of a vehicle crossing the span."""

    load_kn: float
    offset_m: float

    def __post_init__(self) -> None:
        if self.load_kn <= 0.0 or self.offset_m < 0.0:
            raise ValidationError("axle load positive, offset nonnegative")


def moment_ordinate(*, span_m: float, section_m: float, load_position_m: float) -> float:
    """Influence ordinate for moment at a section."""
    require_positive_fields(span_m=span_m)
    if not 0.0 <= section_m <= span_m or not 0.0 <= load_position_m <= span_m:
        raise ValidationError("positions must lie on the span")
    if load_position_m <= section_m:
        return load_position_m * (span_m - section_m) / span_m
    return section_m * (span_m - load_position_m) / span_m


def worst_moment_placement(
    *,
    span_m: float,
    section_m: float,
    axles: list[Axle],
    step_m: float = 0.5,
) -> dict[str, Any]:
    """Slide an axle train for maximum moment at the section.

    Every placement sums axle loads times ordinates;
    the worst placement and its moment state the
    rating demand without guessing positions.
    """
    require_positive_fields(span_m=span_m, step_m=step_m)
    if not axles:
        raise ValidationError("at least one axle is required")
    train_length = max(axle.offset_m for axle in axles)
    best_moment = 0.0
    best_start = 0.0
    start = -train_length
    while start <= span_m:
        moment = 0.0
        for axle in axles:
            position = start + axle.offset_m
            if 0.0 <= position <= span_m:
                moment += axle.load_kn * moment_ordinate(
                    span_m=span_m, section_m=section_m, load_position_m=position
                )
        if moment > best_moment:
            best_moment = moment
            best_start = start
        start += step_m
    return {
        "state": "worst_placement_found",
        "max_moment_knm": round(best_moment, 4),
        "train_start_m": round(best_start, 4),
        "axles_on_span": sum(1 for axle in axles if 0.0 <= best_start + axle.offset_m <= span_m),
    }


def shear_envelope(
    *,
    span_m: float,
    axles: list[Axle],
    sections: int = 10,
) -> dict[str, Any]:
    """Maximum shear at evenly spaced sections under the train.

    Shear influence ordinates jump at the section;
    sliding the train section by section builds the
    envelope stirrup design follows.
    """
    require_positive_fields(span_m=span_m)
    if not axles or sections < 2:
        raise ValidationError("axles and at least two sections are required")
    envelope: list[float] = []
    for index in range(sections + 1):
        section_m = span_m * index / sections
        worst = 0.0
        start = -max(axle.offset_m for axle in axles)
        while start <= span_m:
            shear = 0.0
            for axle in axles:
                position = start + axle.offset_m
                if 0.0 <= position <= span_m:
                    ordinate = (
                        -position / span_m if position < section_m else (span_m - position) / span_m
                    )
                    shear += axle.load_kn * ordinate
            worst = max(worst, abs(shear))
            start += 0.5
        envelope.append(round(worst, 4))
    return {
        "state": "shear_envelope_computed",
        "section_shears_kn": envelope,
        "peak_shear_kn": max(envelope),
    }
