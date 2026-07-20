"""Tests for research programme."""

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
