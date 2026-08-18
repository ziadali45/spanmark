"""Tests for embodied carbon accounting."""

from spanmark.carbon_accounting import MaterialQuantity, embodied_carbon


def test_embodied_carbon() -> None:
    result = embodied_carbon(
        quantities=[
            MaterialQuantity(material="concrete_m3", quantity=100.0),
            MaterialQuantity(material="steel_t", quantity=10.0),
        ]
    )
    assert result["total_tonnes_co2e"] == 56.5
    assert result["dominant_material"] == "concrete_m3"
