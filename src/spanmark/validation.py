"""Shared input validation.

Every domain module validates through these helpers so a rule (for example
"money is integer cents, fractional cents are refused") has exactly one
home. Helpers raise ValidationError; they never clamp, default, or skip.
"""

from __future__ import annotations

import math
import re
from collections.abc import Collection
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, TypeVar

from spanmark.errors import ValidationError

_CODE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")

# Standard gravity, shared by every screening calculation so
# wind, water, road, and seismic arithmetic cannot drift apart.
GRAVITY_M_S2 = 9.81

# Mean year length for life, rate, and ageing arithmetic;
# one definition so every register ages at the same speed.
DAYS_PER_YEAR = 365.25
HOURS_PER_YEAR = DAYS_PER_YEAR * 24.0


def require_text(value: str, field: str, *, max_length: int = 200) -> str:
    text = value.strip()
    if not text:
        raise ValidationError(f"{field} must not be blank")
    if len(text) > max_length:
        raise ValidationError(f"{field} must be at most {max_length} characters")
    return text


def optional_text(value: str, field: str, *, max_length: int) -> str:
    """Trimmed optional text; overlong input is refused, never truncated."""
    text = value.strip()
    if len(text) > max_length:
        raise ValidationError(f"{field} must be at most {max_length} characters")
    return text


def require_code(value: str, field: str = "code") -> str:
    code = value.strip()
    if not _CODE_RE.match(code):
        raise ValidationError(
            f"{field} must start alphanumeric and contain only letters, "
            "digits, dot, underscore or hyphen (max 64 characters)"
        )
    return code


def require_actor(value: str) -> str:
    return require_text(value, "actor", max_length=120)


def require_choice(value: str, field: str, choices: Collection[str]) -> str:
    """Validate against a tuple of choices or a lookup table's keys."""
    if value not in choices:
        raise ValidationError(f"{field} must be one of: {', '.join(choices)}")
    return value


def optional_choice(value: str | None, field: str, choices: Collection[str]) -> str | None:
    """Validate an optional filter value; None means unfiltered."""
    return None if value is None else require_choice(value, field, choices)


def require_int_range(value: int, field: str, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError(f"{field} must be an integer")
    if value < low or value > high:
        raise ValidationError(f"{field} must be between {low} and {high}")
    return value


def require_count(value: int, field: str, *, max_count: int, min_count: int = 1) -> int:
    """A whole-unit count: legs, rods, passes, cycles.

    Fractional counts are caller errors, not measurements;
    one definition so every screening rejects them alike.
    """
    return require_int_range(value, field, min_count, max_count)


def require_positive(value: float, field: str, *, max_value: float = 1_000_000.0) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(f"{field} must be a number")
    number = float(value)
    if number != number or number in (float("inf"), float("-inf")):
        raise ValidationError(f"{field} must be finite")
    if number <= 0 or number > max_value:
        raise ValidationError(f"{field} must be greater than 0 and at most {max_value:g}")
    return number


def require_positive_fields(**fields: float) -> None:
    """Every named field must be a positive finite number."""
    for field, value in fields.items():
        require_positive(value, field, max_value=1e12)


def require_nonnegative_fields(**fields: float) -> None:
    """Every named field must be zero or more, and finite."""
    for field, value in fields.items():
        require_nonnegative(value, field, max_value=1e12)


def require_share(value: float, field: str) -> float:
    """A share of a whole, between none and all of it.

    Cover, saturation, utilisation, and capture shares are the
    same bounded quantity in every screen; stating the bounds
    once keeps a share from being validated as a percentage in
    one module and a ratio in another.
    """
    return require_finite_range(value, field, 0.0, 1.0)


def require_percent(value: float, field: str) -> float:
    """A percentage, between none and all of it, stated once.

    Blockage, breakdown, and deterioration percentages share
    one bound; a screen that validates its own invites a
    reading of 140 percent to slip into whichever module
    forgot, and invites share-versus-percent confusion.
    """
    return require_finite_range(value, field, 0.0, 100.0)


def require_whole(value: int, field: str, *, max_value: float, min_value: float = 0.0) -> float:
    """A whole-number tally carried as a float for ratio maths.

    Fleet screens count bridges, measures, and migrations,
    then divide by those counts; validating the tally as a
    bounded float in one place keeps the float() cast and
    the lower bound from being restated at every call site,
    where one screen's forgotten minimum becomes a division
    by a count that was never there.
    """
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError(f"{field} must be a whole-number tally")
    tally = float(value)
    if tally < min_value or tally > max_value:
        raise ValidationError(f"{field} must be between {min_value:g} and {max_value:g}")
    return tally


def require_nonnegative(value: float, field: str, *, max_value: float) -> float:
    """A measured magnitude that cannot fall below zero.

    Settlement, void depth, moment, and roughness are sizes,
    not signed quantities; a negative reading is a sensor or
    transcription error, and validating the zero floor in
    one place keeps screens from each restating it with a
    different ceiling convention.
    """
    return require_finite_range(value, field, 0.0, max_value)


def require_span_m(span_m: float) -> float:
    """A bridge span in metres, bounded once for every screen."""
    return require_positive(span_m, "span_m", max_value=2_000.0)


def require_concrete_strength_mpa(concrete_strength_mpa: float) -> float:
    """Concrete strength in MPa, bounded once for every screen."""
    return require_positive(concrete_strength_mpa, "concrete_strength_mpa", max_value=150.0)


def require_deck_area_m2(deck_area_m2: float) -> float:
    """Deck area in square metres, bounded once for every screen."""
    return require_positive(deck_area_m2, "deck_area_m2", max_value=1_000_000.0)


def require_modulus_gpa(modulus_gpa: float) -> float:
    """Elastic modulus in GPa, bounded once for every screen."""
    return require_positive(modulus_gpa, "modulus_gpa", max_value=300.0)


def require_deck_length_m(deck_length_m: float) -> float:
    """Deck length in metres, bounded once for every screen."""
    return require_positive(deck_length_m, "deck_length_m", max_value=5_000.0)


def require_cover_mm(cover_mm: float) -> float:
    """Concrete cover in millimetres, bounded once for every screen."""
    return require_positive(cover_mm, "cover_mm", max_value=200.0)


def require_pile_length_m(pile_length_m: float) -> float:
    """Pile length in metres, bounded once for every screen."""
    return require_positive(pile_length_m, "pile_length_m", max_value=200.0)


def require_pier_width_m(pier_width_m: float) -> float:
    """Pier width in metres, bounded once for every screen."""
    return require_positive(pier_width_m, "pier_width_m", max_value=50.0)


def require_design_life_years(design_life_years: float) -> float:
    """Design life in years, bounded once for every screen.

    Two centuries is the longest life any screen prices; a
    longer claim is a caller error, and stating the bound
    once keeps one module from quietly accepting what
    another refuses.
    """
    return require_positive(design_life_years, "design_life_years", max_value=200.0)


def require_deck_width_m(deck_width_m: float) -> float:
    """Deck width in metres, bounded once for every screen."""
    return require_positive(deck_width_m, "deck_width_m", max_value=100.0)


def require_slab_thickness_mm(slab_thickness_mm: float) -> float:
    """Slab thickness in millimetres, bounded once for every screen."""
    return require_positive(slab_thickness_mm, "slab_thickness_mm", max_value=1_000.0)


def require_diameter_m(diameter_m: float) -> float:
    """Cylinder diameter in metres, bounded once for every screen."""
    return require_positive(diameter_m, "diameter_m", max_value=5.0)


def parse_date(value: str, field: str) -> date:
    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        raise ValidationError(f"{field} must be an ISO date (YYYY-MM-DD)") from None


def parse_cents(value: str, field: str) -> int:
    """Parse a decimal money string into integer cents, exactly.

    Fractional cents are refused rather than rounded: rounding money
    silently is how budgets drift away from invoices.
    """
    try:
        amount = Decimal(value.strip())
    except InvalidOperation:
        raise ValidationError(f"{field} must be a decimal amount") from None
    if not amount.is_finite():
        raise ValidationError(f"{field} must be finite")
    cents = amount * 100
    if cents != cents.to_integral_value():
        raise ValidationError(f"{field} must not contain fractional cents")
    return int(cents)


def require_cents(value: int, field: str, *, allow_zero: bool = True) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError(f"{field} must be integer cents")
    if value < 0 or (value == 0 and not allow_zero):
        bound = "non-negative" if allow_zero else "positive"
        raise ValidationError(f"{field} must be {bound} integer cents")
    return value


def add_months(start: date, months: int) -> date:
    """Add calendar months, clamping the day to the target month's end."""
    total = (start.year * 12 + (start.month - 1)) + months
    year, month_zero = divmod(total, 12)
    month = month_zero + 1
    next_month_first = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    last_day = (next_month_first - date(year, month, 1)).days
    return date(year, month, min(start.day, last_day))


def require_horizon_years(horizon_years: int) -> int:
    """Planning horizon bound shared by every programme view.

    Fifty years is the longest span any register plans over; a
    longer horizon is a caller error, never silently capped.
    """
    if isinstance(horizon_years, bool) or not isinstance(horizon_years, int):
        raise ValidationError("horizon_years must be an integer")
    if horizon_years < 0 or horizon_years > 50:
        raise ValidationError("horizon_years must be between 0 and 50")
    return horizon_years


def life_due_on(start_on: str, field: str, life_years: int) -> str:
    """Date a life-limited asset falls due: start plus whole years.

    Calendar years, not 365-day blocks, so a bearing installed on
    a leap day falls due on the same calendar date its design life
    ends, clamped to the month end where needed.
    """
    return add_months(parse_date(start_on, field), life_years * 12).isoformat()


def require_window(
    starts_on: str,
    ends_on: str,
    *,
    start_field: str = "starts_on",
    end_field: str = "ends_on",
    strict: bool = False,
) -> tuple[date, date]:
    """Parse a date window and refuse an end before its start."""
    starts = parse_date(starts_on, start_field)
    ends = parse_date(ends_on, end_field)
    if ends < starts or (strict and ends == starts):
        wording = "must be after" if strict else "must not be before"
        raise ValidationError(f"{end_field} {wording} {start_field}")
    return starts, ends


def require_finite_range(value: float, field: str, low: float, high: float) -> float:
    """A finite measurement inside an inclusive physical range."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(f"{field} must be a number")
    number = float(value)
    if not math.isfinite(number) or number < low or number > high:
        raise ValidationError(f"{field} must be between {low:g} and {high:g}")
    return number


def median(values: Collection[float]) -> float:
    """Median of a non-empty collection, halves averaged.

    Latency medians and Theil-Sen slopes both need the middle
    value stated the same way; one definition so an even
    count cannot average in one view and pick a side in
    another. Callers guarantee at least one value.
    """
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return float(ordered[middle])
    return (ordered[middle - 1] + ordered[middle]) / 2.0


def percent_change(value: float, base: float) -> float:
    """Signed percentage change of a value against its base.

    Tension deviation, prestress loss, estimate variance,
    and drag increase are the same signed ratio; one
    definition so the sign convention cannot drift between
    registers. Callers round and guard a zero base.
    """
    return 100.0 * (value - base) / base


def dynamic_pressure_kpa(
    *, density_kg_m3: float, speed_m_s: float, coefficient: float = 1.0
) -> float:
    """Dynamic pressure of a moving fluid, kilopascals.

    Powder snow, debris flow, tsunami water, and river
    current all load a face with half density times speed
    squared; one definition so the drag coefficient is the
    only thing each screen states for itself.
    """
    return 0.5 * density_kg_m3 * coefficient * speed_m_s**2 / 1000.0


def runout_distance_m(*, vertical_drop_m: float, runout_ratio: float) -> float:
    """Horizontal reach of a gravity flow from its drop.

    Avalanche snow and landslide debris both state reach as
    a ratio over vertical drop (the angle of reach); one
    definition so both screens measure the same geometry.
    """
    drop = require_positive(vertical_drop_m, "vertical_drop_m", max_value=5_000.0)
    ratio = require_positive(runout_ratio, "runout_ratio", max_value=20.0)
    return drop * ratio


def cylindrical_area_m2(*, diameter_m: float, length_m: float) -> float:
    """Wall area of a cylinder: pile shaft, anchor bond, borehole.

    Bond and friction capacities are a stress over this area;
    one definition so every buried cylinder is measured alike.
    """
    diameter = require_positive(diameter_m, "diameter_m", max_value=100.0)
    length = require_positive(length_m, "length_m", max_value=1_000.0)
    return math.pi * diameter * length


def kmh_to_m_s(speed_kmh: float) -> float:
    """Kilometres per hour to metres per second, one definition."""
    return speed_kmh / 3.6


def circle_area(diameter: float) -> float:
    """Area of a circle from its diameter, in square units."""
    return math.pi * diameter**2 / 4.0


def bend_resultant(force: float, angle_deg: float) -> float:
    """Resultant of two equal forces meeting at a bend angle.

    Pressure thrust at a pipe bend and rope load over an
    edge are the same vector sum; one definition so both
    screens resolve the angle alike.
    """
    return 2.0 * force * math.sin(math.radians(angle_deg / 2.0))


def natural_period_s(*, mass_tonnes: float, stiffness_kn_per_m: float) -> float:
    """Period of a mass on a spring, tonnes and kN/m cancelling.

    Isolation bearings and seismic response share the same
    oscillator; one definition so both screens agree on
    the period they are arguing about.
    """
    mass = require_positive(mass_tonnes, "mass_tonnes", max_value=1_000_000.0)
    stiffness = require_positive(stiffness_kn_per_m, "stiffness_kn_per_m", max_value=10_000_000.0)
    return 2.0 * math.pi * math.sqrt(mass / stiffness)


def weight_moment_knm(*, mass_tonnes: float, centre_distance_m: float) -> float:
    """Moment of a mass about a pivot, in kilonewton-metres.

    Bascule leaves and access platforms resist overturning
    with the same weight-times-lever arithmetic; one
    definition so both screens balance alike.
    """
    mass = require_positive(mass_tonnes, "mass_tonnes", max_value=100_000.0)
    distance = require_positive(centre_distance_m, "centre_distance_m", max_value=200.0)
    return round(mass * GRAVITY_M_S2 * distance, 4)


def elastic_extension_mm(
    *, force_kn: float, length_m: float, area_mm2: float, modulus_gpa: float
) -> float:
    """Axial elastic stretch of a bar, strand, or tendon.

    Anchor free lengths and prestressing tendons obey the
    same Hooke's-law arithmetic; one definition so proof
    tests and lift-off checks measure stretch alike.
    """
    force = require_positive(force_kn, "force_kn", max_value=100_000.0)
    length = require_positive(length_m, "length_m", max_value=500.0)
    area = require_positive(area_mm2, "area_mm2", max_value=100_000.0)
    modulus = require_positive(modulus_gpa, "modulus_gpa", max_value=300.0)
    return round(force * 1_000.0 * length * 1_000.0 / (area * modulus * 1_000.0), 4)


def require_above(value: float, field: str, threshold: float, threshold_field: str) -> float:
    """A validated measurement strictly above another quantity."""
    if value <= threshold:
        raise ValidationError(f"{field} must exceed {threshold_field}")
    return value


def require_below(
    value: float,
    field: str,
    limit: float,
    limit_field: str,
    *,
    allow_equal: bool = False,
) -> float:
    """A validated measurement below another quantity."""
    if value > limit or (value == limit and not allow_equal):
        wording = "must not exceed" if allow_equal else "must be below"
        raise ValidationError(f"{field} {wording} {limit_field}")
    return value


CONFIDENCE_Z = {80: 0.842, 90: 1.282, 95: 1.645}


def require_confidence_z(confidence_pct: int) -> float:
    """One-sided normal quantile for a stated confidence level.

    Contingency and reserve pricing both scale a spread
    by confidence; the table and its refusal live here
    so the two never drift to different quantiles.
    """
    confidence = require_count(confidence_pct, "confidence_pct", max_count=100)
    if confidence not in CONFIDENCE_Z:
        raise ValidationError("confidence_pct must be one of: 80, 90, 95")
    return CONFIDENCE_Z[confidence]


def require_life_years(life_years: int) -> int:
    """Design or service life bound shared by lifecycle arithmetic."""
    return require_count(life_years, "life_years", max_count=500)


def require_sample_count(count: int, field: str) -> int:
    """Sample-size bound shared by statistical screens."""
    return require_count(count, field, max_count=10_000_000)


def require_months(months: int, field: str) -> int:
    """Month-count bound shared by contract arithmetic."""
    return require_count(months, field, max_count=1200)


def require_weeks(weeks: int, field: str) -> int:
    """Week-count bound shared by programme arithmetic."""
    return require_count(weeks, field, max_count=5200)


def require_days(days: int, field: str) -> int:
    """Day-count bound shared by schedule arithmetic."""
    return require_count(days, field, max_count=36_500)


def require_population(count: int, field: str) -> int:
    """Population-count bound shared by register arithmetic."""
    return require_count(count, field, max_count=1_000_000)


def require_fleet(count: int, field: str) -> int:
    """Fleet-scale count bound shared by portfolio arithmetic."""
    return require_count(count, field, max_count=100_000)


def require_years(years: int, field: str) -> int:
    """Year-count bound shared by lifecycle arithmetic."""
    return require_count(years, field, max_count=500)


def require_nonempty(items: Any, field: str) -> Any:
    """A collection that must carry at least one entry."""
    if not items:
        raise ValidationError(f"{field} must not be empty")
    return items


def require_active(row: dict[str, Any], kind: str) -> None:
    """Refuse work for an inactive contractor or crew.

    Both registers carry an ``active`` flag and a code; the
    refusal wording is shared so callers name only the kind.
    """
    if not row["active"]:
        raise ValidationError(f"{kind} {row['code']} is inactive")


def state_result(state: str, **fields: Any) -> dict[str, Any]:
    """A screening answer: measured fields plus their verdict state."""
    return {**fields, "state": state}


def rows_with_state(rows: list[dict[str, Any]], state_for: Any) -> list[dict[str, Any]]:
    """Attach each row's verdict state, one shape for every list.

    List endpoints across the registers each attach a state
    derived from the row; the loop and the merge live here so
    a register states only its vocabulary.
    """
    for row in rows:
        row.update(state_result(state_for(row)))
    return rows


def verdict_result(
    *checks: tuple[bool, str], ok_state: str = "acceptable", **fields: Any
) -> dict[str, Any]:
    """A screening verdict and its measured fields in one answer.

    Most screens end the same way: judge the failure modes
    in priority order, then return the measurements beside
    the state. Stating that pairing once keeps the verdict
    from drifting away from the numbers that produced it.
    """
    for failed, state in checks:
        if failed:
            return state_result(state, **fields)
    return state_result(ok_state, **fields)


def lookup_table_value(table: dict[str, float], key: str, default_key: str) -> tuple[float, bool]:
    """Table value for a named class, with a stated fallback.

    Screening tables name conditions an inspector picks
    from; an unrecognised name must not silently price as
    the best case, so the caller states the fallback class
    and learns whether the name was known at all.
    """
    value = table.get(key)
    if value is None:
        return table[default_key], False
    return value, True


def classify_band(value: float, bands: tuple[tuple[float, str], ...], above_state: str) -> str:
    """First band whose limit the value stays within, else above.

    Density classes, spreading bands, and comfort classes
    are all ascending limits with names; the walk lives
    here once so no screen invents its own boundary rule.
    """
    for limit, label in bands:
        if value <= limit:
            return label
    return above_state


RowT = TypeVar("RowT", bound=tuple[object, ...])


def lookup_named_row(rows: tuple[RowT, ...], key: str, default_index: int) -> tuple[RowT, bool]:
    """Named row from a screening table, with a stated fallback.

    Tables of classes with several figures each are walked
    by name in several screens; the walk and the unknown
    flag live here once.
    """
    for row in rows:
        if row[0] == key:
            return row, True
    return rows[default_index], False


def band_value(value: float, bands: tuple[tuple[float, float], ...]) -> float:
    """Figure for the first band limit the value stays within.

    Creep coefficients by loading age and similar stepped
    tables state a figure per limit; past the last limit
    the last figure holds.
    """
    for limit, figure in bands:
        if value <= limit:
            return figure
    return bands[-1][1]


def validation_profile(
    *,
    submissions: int,
    rejected_for_range: int,
    rejected_for_format: int,
    rejected_for_missing: int,
    median_fields_per_submission: float,
) -> dict[str, Any]:
    """Which validation failures dominate, and what they mean.

    Range rejections mean users enter values the domain
    forbids — or the domain forbids values reality
    produces, and the two need telling apart before
    either is fixed. Format rejections are interface
    friction; missing-field rejections on long forms
    are form design failing, not users failing.
    Submission length states whether the form asks
    for a record or an essay.
    """
    total = require_finite_range(float(submissions), "submissions", 1.0, 100_000_000.0)
    by_range = require_finite_range(
        float(rejected_for_range), "rejected_for_range", 0.0, 100_000_000.0
    )
    by_format = require_finite_range(
        float(rejected_for_format), "rejected_for_format", 0.0, 100_000_000.0
    )
    by_missing = require_finite_range(
        float(rejected_for_missing), "rejected_for_missing", 0.0, 100_000_000.0
    )
    fields = require_finite_range(
        median_fields_per_submission, "median_fields_per_submission", 0.0, 10_000.0
    )
    rejected = by_range + by_format + by_missing
    rejection_share = rejected / total
    return verdict_result(
        (rejection_share >= 0.25, "quarter_of_submissions_rejected"),
        (
            by_range > by_format + by_missing and rejected > 0,
            "range_rules_fight_reality_check_bounds",
        ),
        (fields >= 40.0 and by_missing >= by_format, "long_form_missing_fields_by_design"),
        (by_format > by_range and rejected > 0, "format_friction_dominates"),
        ok_state="validation_profile_ordinary",
        rejection_share=round(rejection_share, 4),
        rejected_total=int(rejected),
        median_fields_per_submission=fields,
    )
