from __future__ import annotations

import pytest

from spanmark import bridges, structure
from spanmark.errors import ConflictError, NotFoundError, StateError, ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge, make_element, make_span


def test_create_and_fetch_bridge(store: Store) -> None:
    bridge = make_bridge(store)
    assert bridge["id"] == 1
    assert bridge["status"] == "open"
    assert bridges.get_bridge_by_code(store, "BR-001")["name"] == "River Crossing"


def test_duplicate_bridge_code_conflicts(store: Store) -> None:
    make_bridge(store)
    with pytest.raises(ConflictError):
        make_bridge(store)


def test_missing_bridge_is_not_found(store: Store) -> None:
    with pytest.raises(NotFoundError) as caught:
        bridges.get_bridge(store, 42)
    assert caught.value.exit_code == 1


def test_bridge_validation_rejects_bad_year_and_lanes(store: Store) -> None:
    with pytest.raises(ValidationError):
        bridges.create_bridge(
            store,
            actor=ACTOR,
            code="X1",
            name="n",
            route="r",
            crossing="c",
            year_built=1600,
            length_m=10,
            width_m=5,
            lanes=1,
            owner="o",
        )
    with pytest.raises(ValidationError):
        bridges.create_bridge(
            store,
            actor=ACTOR,
            code="X1",
            name="n",
            route="r",
            crossing="c",
            year_built=2000,
            length_m=10,
            width_m=5,
            lanes=0,
            owner="o",
        )


def test_blank_actor_refused(store: Store) -> None:
    with pytest.raises(ValidationError, match="actor"):
        bridges.create_bridge(
            store,
            actor=" ",
            code="X1",
            name="n",
            route="r",
            crossing="c",
            year_built=2000,
            length_m=10,
            width_m=5,
            lanes=1,
            owner="o",
        )


def test_status_transitions_and_retired_is_terminal(store: Store) -> None:
    bridge = make_bridge(store)
    restricted = bridges.set_bridge_status(
        store, actor=ACTOR, bridge_id=bridge["id"], status="restricted"
    )
    assert restricted["status"] == "restricted"
    with pytest.raises(StateError):
        bridges.set_bridge_status(store, actor=ACTOR, bridge_id=bridge["id"], status="restricted")
    bridges.set_bridge_status(store, actor=ACTOR, bridge_id=bridge["id"], status="retired")
    with pytest.raises(StateError):
        bridges.set_bridge_status(store, actor=ACTOR, bridge_id=bridge["id"], status="open")


def test_list_bridges_search_escapes_like_wildcards(store: Store) -> None:
    make_bridge(store, code="BR-001")
    make_bridge(store, code="BR-002")
    assert len(bridges.list_bridges(store, search="BR-00")) == 2
    assert bridges.list_bridges(store, search="%") == []
    assert len(bridges.list_bridges(store, status="open")) == 2
    assert bridges.list_bridges(store, status="closed") == []


def test_span_lengths_cannot_exceed_bridge(store: Store) -> None:
    bridge = make_bridge(store, length_m=100.0)
    make_span(store, bridge["id"], number=1)
    with pytest.raises(ValidationError, match="exceed"):
        structure.add_span(
            store,
            actor=ACTOR,
            bridge_id=bridge["id"],
            number=2,
            length_m=50.0,
            structure_type="beam",
            material="steel",
            clearance_m=5.0,
        )


def test_duplicate_span_number_conflicts(store: Store) -> None:
    bridge = make_bridge(store)
    make_span(store, bridge["id"], number=1)
    with pytest.raises(ConflictError):
        make_span(store, bridge["id"], number=1)


def test_element_condition_states_must_sum(store: Store) -> None:
    bridge = make_bridge(store)
    span = make_span(store, bridge["id"])
    with pytest.raises(ValidationError, match="sum"):
        structure.add_element(
            store,
            actor=ACTOR,
            span_id=span["id"],
            kind="deck",
            quantity=100.0,
            unit="m2",
            cs1=50.0,
            cs2=20.0,
            cs3=8.0,
            cs4=2.0,
        )
    element = make_element(store, span["id"])
    updated = structure.update_element_condition(
        store,
        actor=ACTOR,
        element_id=element["id"],
        cs1=60.0,
        cs2=25.0,
        cs3=10.0,
        cs4=5.0,
    )
    assert updated["cs4"] == 5.0
    assert [row["kind"] for row in structure.list_elements(store, bridge["id"])] == ["deck"]


def test_record_completeness_missing_rating_dominates() -> None:
    # Everything recorded except the load rating: score
    # 0.85, but the verdict names the rating first.
    result = bridges.record_completeness(
        elements_recorded_share=1.0,
        spans_recorded_share=1.0,
        inspections_recorded_share=1.0,
        drawings_held_share=1.0,
        load_rating_current=0,
    )
    assert result["completeness_score"] == 0.85
    assert result["weakest_part"] == "load_rating"
    assert result["state"] == "no_current_load_rating_on_record"


def test_condition_state_balance_growing_tail() -> None:
    # Index 100*(0.6 + 0.1875 + 0.02) = 80.75 looks sound,
    # but the severe tail grew from 3% to 10%.
    result = structure.condition_state_balance(
        cs1_share=0.6,
        cs2_share=0.25,
        cs3_share=0.05,
        cs4_share=0.10,
        previous_cs4_share=0.03,
    )
    assert result["weighted_condition_index"] == 80.75
    assert result["severe_tail_growth"] == 0.07
    assert result["state"] == "severe_tail_growing_fast"


def test_status_dwell_restriction_as_strategy() -> None:
    result = bridges.status_dwell(
        bridges_restricted=20,
        bridges_closed=2,
        median_restricted_days=1_500.0,
        median_closed_days=400.0,
        restrictions_without_review_date=2,
    )
    assert result["bridges_restricted"] == 20
    assert result["state"] == "restriction_has_become_the_strategy"


def test_element_coverage_blind_spots() -> None:
    result = structure.element_coverage(
        bridges_total=100,
        bridges_with_elements=60,
        elements_total=900,
        elements_never_inspected_share=0.1,
        spans_without_elements=30,
        spans_total=120,
    )
    assert result["bridge_coverage_share"] == 0.6
    assert result["elements_per_bridge"] == 9.0
    assert result["state"] == "third_of_bridges_have_no_elements"


def test_inventory_currency_missing() -> None:
    result = bridges.inventory_currency(
        bridges_total=500,
        bridges_verified_last_cycle=400,
        median_years_since_verification=3.0,
        fields_changed_share=0.1,
        bridges_not_found_share=0.04,
    )
    assert result["verification_coverage_share"] == 0.8
    assert result["state"] == "register_invents_bridges_ground_lost"


def test_element_granularity_coarse() -> None:
    result = structure.element_granularity(
        elements_total=500,
        elements_with_quantity_share=0.9,
        median_elements_per_span=1.0,
        elements_merged_share=0.2,
        condition_states_recorded_share=0.9,
    )
    assert result["median_elements_per_span"] == 1.0
    assert result["state"] == "one_element_per_span_failures_hidden"
