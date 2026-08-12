"""Tests for research programme."""

import pytest

from spanmark.errors import ValidationError
from spanmark.research_programme import findings_uptake, research_portfolio


def test_research_portfolio() -> None:
    result = research_portfolio(
        projects_total=20,
        projects_on_track=18,
        budget_spent_share=0.5,
        time_elapsed_share=0.5,
    )
    assert result["on_track_share"] == 0.9
    assert result["state"] == "portfolio_healthy"


def test_findings_uptake() -> None:
    result = findings_uptake(
        findings_published=50,
        findings_adopted=20,
        years_since_publication=3.0,
    )
    assert result["uptake_share"] == 0.4
    assert result["state"] == "uptake_moderate_disseminate_more"


def test_research_portfolio_bands() -> None:
    intervention = research_portfolio(
        projects_total=20, projects_on_track=10, budget_spent_share=0.5, time_elapsed_share=0.5
    )
    assert intervention["on_track_share"] == 0.5
    assert intervention["state"] == "portfolio_intervention_needed"
    watch = research_portfolio(
        projects_total=20, projects_on_track=14, budget_spent_share=0.5, time_elapsed_share=0.5
    )
    assert watch["on_track_share"] == 0.7
    assert watch["state"] == "portfolio_watch"
    with pytest.raises(ValidationError, match=r"shares must be in"):
        research_portfolio(
            projects_total=20, projects_on_track=14, budget_spent_share=1.5, time_elapsed_share=0.5
        )


def test_findings_uptake_bands() -> None:
    strong = findings_uptake(
        findings_published=50, findings_adopted=40, years_since_publication=3.0
    )
    assert strong["uptake_share"] == 0.8
    assert strong["state"] == "uptake_strong"
    poor = findings_uptake(findings_published=50, findings_adopted=10, years_since_publication=3.0)
    assert poor["uptake_share"] == 0.2
    assert poor["state"] == "uptake_poor_review_relevance"
