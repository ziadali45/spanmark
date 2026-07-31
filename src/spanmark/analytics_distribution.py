"""Distribution analytics: shape, spread, and concentration.

These checks describe how values are spread — skew,
relative variability, inequality across bridges — and
whether a summary statistic is hiding the shape that
matters for planning.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    require_above,
    require_below,
    require_finite_range,
    require_population,
    require_share,
    verdict_result,
)


def base_rate_neglect(
    *,
    test_sensitivity_share: float,
    false_positive_share: float,
    prevalence_share: float,
) -> dict[str, Any]:
    """Posterior probability a flagged defect is real.

    Accurate tests on rare defects mostly flag
    false alarms. Bayes with the prevalence
    states the share of flags worth a crew visit.
    """
    sensitivity = require_share(test_sensitivity_share, "test_sensitivity_share")
    false_positive = require_share(false_positive_share, "false_positive_share")
    prevalence = require_share(prevalence_share, "prevalence_share")
    true_flags = sensitivity * prevalence
    false_flags = false_positive * (1.0 - prevalence)
    total = true_flags + false_flags
    require_above(total, "flag rate", 0.0, "zero")
    posterior = true_flags / total
    return verdict_result(
        (posterior < 0.5, "most_flags_false_alarms"),
        (posterior >= 0.9, "flags_nearly_always_real"),
        ok_state="flags_mostly_real",
        posterior_share=round(posterior, 4),
        false_alarm_share=round(1.0 - posterior, 4),
    )


def interquartile_check(
    *,
    first_quartile: float,
    median_value: float,
    third_quartile: float,
) -> dict[str, Any]:
    """Quartile ordering and skew of a distribution.

    Median position inside the interquartile
    range states skew without assuming a shape.
    Crossed quartiles betray broken aggregation.
    """
    first = require_finite_range(first_quartile, "first_quartile", -1e12, 1e12)
    middle = require_finite_range(median_value, "median_value", -1e12, 1e12)
    third = require_finite_range(third_quartile, "third_quartile", -1e12, 1e12)
    crossed = not (first <= middle <= third)
    width = third - first
    position = (middle - first) / width if width > 0 else None
    return verdict_result(
        (crossed, "quartiles_crossed"),
        (position is not None and position <= 0.25, "median_low_in_range_right_skew"),
        (position is not None and position >= 0.75, "median_high_in_range_left_skew"),
        ok_state="distribution_near_symmetric",
        interquartile_range=round(width, 4),
        median_position=round(position, 4) if position is not None else None,
    )


def entropy_check(
    *,
    categories: int,
    largest_share: float,
) -> dict[str, Any]:
    """Category concentration against uniform spread.

    Largest share against the uniform benchmark
    states whether a classification carries
    information or merely labels.
    """
    count = require_population(categories, "categories")
    largest = require_share(largest_share, "largest_share")
    uniform = 1.0 / count
    require_below(uniform, "uniform share", largest, "largest_share", allow_equal=True)
    return verdict_result(
        (largest >= 0.8, "one_category_dominates"),
        (largest >= uniform * 3, "concentration_triple_uniform"),
        ok_state="categories_spread",
        uniform_share=round(uniform, 4),
        concentration_multiple=round(largest / uniform, 4),
    )
