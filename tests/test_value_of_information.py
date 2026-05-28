"""Tests for value of inspection information."""

from spanmark.value_of_information import inspection_value


def test_inspection_value() -> None:
    result = inspection_value(
        defect_probability=0.3,
        repair_cost_now=100.0,
        failure_cost=1000.0,
        inspection_cost=10.0,
    )
    assert result["uninformed_expected_cost"] == 100.0
    assert result["state"] == "inspection_pays_for_itself"
