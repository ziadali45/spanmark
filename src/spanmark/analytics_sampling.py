"""Sampling and detection analytics over inspection records.

The store-backed summaries in ``spanmark.analytics`` report
what the records show. These checks size the looking itself:
how much to inspect before a clean result means anything,
how long queues really wait, and how often recurrence must
be watched before a pattern is believed.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    require_count,
    require_finite_range,
    require_positive,
    verdict_result,
)


def detection_sample_size(
    *,
    defect_prevalence_share: float,
    confidence_share: float,
    elements_available: int,
) -> dict[str, Any]:
    """Elements to inspect to be confident of finding a defect.

    Inspecting a sample and finding nothing proves little
    unless the sample was sized for the prevalence worth
    catching. If five percent of elements carry the defect,
    each clean element multiplies the chance of having
    missed them all by 0.95; the sample that drives that
    product under five percent is the smallest inspection
    whose clean result means anything. When the required
    sample exceeds the elements that exist, the honest
    answer is a census, and the achieved confidence of
    inspecting everything is reported instead of a sample
    size nobody can take.
    """
    prevalence = require_finite_range(
        defect_prevalence_share, "defect_prevalence_share", 0.0001, 1.0
    )
    confidence = require_finite_range(confidence_share, "confidence_share", 0.5, 0.999)
    available = require_count(elements_available, "elements_available", max_count=10_000_000)
    if prevalence >= 1.0:
        required = 1
    else:
        required = math.ceil(math.log(1.0 - confidence) / math.log(1.0 - prevalence))
    inspected = min(required, available)
    achieved = 1.0 - (1.0 - prevalence) ** inspected
    return verdict_result(
        (required > available, "census_required_sample_exceeds_population"),
        (required >= available * 0.8, "sample_nearly_a_census"),
        ok_state="sample_sized_for_prevalence",
        required_sample=required,
        elements_available=available,
        inspected_share=round(inspected / available, 4),
        achieved_confidence_share=round(achieved, 4),
        miss_probability_share=round(1.0 - achieved, 4),
    )


def latency_profile(
    *,
    median_days: float,
    p90_days: float,
    target_days: float,
    share_over_target: float,
    oldest_open_days: float,
) -> dict[str, Any]:
    """Judge a queue by its tail, not its median.

    Median latency flatters every queue: half the work
    is always faster than it, however bad the rest gets.
    The ninetieth percentile and the oldest open item
    are where neglect lives, because the items that wait
    longest are usually the ones nobody wants — the
    awkward defect, the disputed invoice, the bridge
    with no owner. A queue whose median meets target
    while its tail runs multiples past it is not meeting
    target; it is meeting the easy half of target.
    """
    median = require_finite_range(median_days, "median_days", 0.0, 10_000.0)
    p90 = require_finite_range(p90_days, "p90_days", 0.0, 10_000.0)
    target = require_positive(target_days, "target_days", max_value=10_000.0)
    over = require_finite_range(share_over_target, "share_over_target", 0.0, 1.0)
    oldest = require_finite_range(oldest_open_days, "oldest_open_days", 0.0, 100_000.0)
    tail_ratio = p90 / median if median > 0 else 0.0
    return verdict_result(
        (oldest >= target * 10.0, "oldest_item_abandoned"),
        (median <= target and p90 >= target * 3.0, "median_flatters_a_long_tail"),
        (over >= 0.5, "majority_over_target"),
        (p90 <= target, "latency_within_target"),
        ok_state="latency_tail_over_target",
        median_days=median,
        p90_days=p90,
        tail_to_median_ratio=round(tail_ratio, 4),
        share_over_target=over,
        oldest_open_days=oldest,
    )
