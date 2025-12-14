"""Shared shape of bridge component registers.

Barriers, bearings, coatings, drainage assets, and expansion joints
are different assets with different fields, but as registers they
share one invariant: each entry belongs to a bridge, carries a code
unique on that bridge, is condition-graded on the 0-9 scale, and
starts life in service. That core is built here once so a change to
the grading scale or the starting status cannot land in one
register and miss the others; each module supplies only its own
validated fields.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from spanmark import planning
from spanmark.errors import ValidationError
from spanmark.store import Store
from spanmark.validation import (
    DAYS_PER_YEAR,
    parse_date,
    require_cents,
    require_choice,
    require_code,
    require_finite_range,
    require_int_range,
    require_positive,
    require_text,
    state_result,
)

# A component leaves service exactly once: it is replaced by a new
# entry or removed outright. Neither end state can return, because
# the physical asset the readings describe no longer exists; a
# successor is registered fresh so its history starts clean.
COMPONENT_STATUSES = ("in_service", "replaced", "removed")
COMPONENT_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "in_service": ("replaced", "removed"),
    "replaced": (),
    "removed": (),
}


def component_values(
    bridge_id: int,
    code: str,
    condition: int,
    place: str | None = None,
    dated: str | None = None,
    *,
    place_key: str = "location",
    dated_key: str = "installed_on",
    **fields: Any,
) -> dict[str, Any]:
    """Validated core values for one component register entry.

    Every entry sits somewhere from some day: the place is
    required text and the day a real date, under whatever names
    the register gives them (a coating zone, a grouted tendon).
    A barrier's place is a side choice its own module validates,
    so it passes no place here. ``fields`` are the register's
    own already-validated columns; the core keys are written
    after them so a register field can never shadow the bridge,
    code, condition, or starting status.
    """
    values = dict(fields)
    if place is not None:
        values[place_key] = require_text(place, place_key)
    if dated is not None:
        values[dated_key] = parse_date(dated, dated_key).isoformat()
    values.update(
        {
            "bridge_id": bridge_id,
            "code": require_code(code),
            "condition": require_int_range(condition, "condition", 0, 9),
            "status": "in_service",
        }
    )
    return values


def reading_values(
    parent_key: str,
    parent_id: int,
    measured_on: str,
    measured_by: str,
    **fields: Any,
) -> dict[str, Any]:
    """Validated core values for one component reading.

    Every reading names its parent asset, the day it was measured,
    and who measured it; the measured quantities themselves are the
    register's own validated fields. Attribution is required text,
    never blank, so a reading always has an accountable source.
    """
    values = dict(fields)
    values.update(
        {
            parent_key: parent_id,
            "measured_on": parse_date(measured_on, "measured_on").isoformat(),
            "measured_by": require_text(measured_by, "measured_by", max_length=120),
        }
    )
    return values


@dataclass(frozen=True)
class RegisterSpec:
    """Where one register lives and what its readings are called.

    The parent table, readings table, human label, and audit
    entity travel together in every reading write, so a register
    states them once as a spec instead of repeating four strings
    at each call site where one could drift from the others.
    """

    table: str
    readings_table: str
    label: str
    # Audit entity defaults to the label underscored; only the
    # two oldest registers, whose reading entity differs from
    # their label, state it explicitly.
    entity: str = ""
    # Most registers audit a reading as "reading"; the two oldest
    # audit it as a plain create against a reading entity, and
    # that history vocabulary is kept rather than rewritten.
    action: str = "reading"
    # Lifecycle moves audit against the parent entity, which for
    # those same two registers differs from the reading entity.
    transition_entity: str = ""

    def __post_init__(self) -> None:
        if not self.entity:
            object.__setattr__(self, "entity", self.label.replace(" ", "_"))


def record_reading(
    store: Store,
    spec: RegisterSpec,
    parent_id: int,
    values: dict[str, Any],
    actor: str,
    detail: str,
) -> dict[str, Any]:
    """Store one component reading under its register's audit words.

    The entity and action come from the spec, so a register's
    audit vocabulary is stated once beside its tables instead of
    being retyped at the write site. The in-service guard itself
    stays in the store transaction.
    """
    return store.create_reading(
        spec.table,
        parent_id,
        spec.label,
        spec.readings_table,
        values,
        actor,
        spec.entity,
        detail,
        spec.action,
    )


def create_component(
    store: Store,
    spec: RegisterSpec,
    values: dict[str, Any],
    actor: str,
    *,
    label: str | None = None,
) -> dict[str, Any]:
    """Register one component under its spec's table and audit words.

    Creation audits against the parent entity — the transition
    entity where a register's reading entity differs — and the
    duplicate-code refusal names the spec label unless the
    register's established wording is shorter, as with joints.
    """
    entity = spec.transition_entity or spec.entity
    return store.create_on_bridge(spec.table, values, actor, entity, label=label or spec.label)


# One register field: its name and a validator taking the raw
# value and field name, returning the stored value.
FieldSpec = tuple[str, Callable[[Any, str], Any]]


def choice_field(values: tuple[str, ...]) -> Callable[[Any, str], Any]:
    return lambda value, field: require_choice(value, field, values)


def positive_field(max_value: float) -> Callable[[Any, str], Any]:
    return lambda value, field: require_positive(value, field, max_value=max_value)


def int_field(low: int, high: int) -> Callable[[Any, str], Any]:
    return lambda value, field: require_int_range(value, field, low, high)


def finite_field(low: float, high: float) -> Callable[[Any, str], Any]:
    return lambda value, field: require_finite_range(value, field, low, high)


def percent_field() -> Callable[[Any, str], Any]:
    """A percentage reading, bounded once for every register.

    Corrosion, blockage, damage, and uptime percentages share
    one bound; stating it per register invites a reading of
    140 percent to slip into whichever register forgot.
    """
    return finite_field(0.0, 100.0)


def cents_field() -> Callable[[Any, str], Any]:
    return lambda value, field: require_cents(value, field)


def date_field() -> Callable[[Any, str], Any]:
    return lambda value, field: parse_date(value, field).isoformat()


# Field specs every renewal-planned register states identically.
# Naming them once keeps the design-life bound and the renewal
# cost rule from drifting between registers that share a
# programme view.
DESIGN_LIFE_FIELD: FieldSpec = ("design_life_years", int_field(1, 60))
RENEWAL_COST_FIELD: FieldSpec = ("renewal_cost_cents", cents_field())


def _with_fields(
    function: Callable[..., dict[str, Any]], names: tuple[str, ...]
) -> Callable[..., dict[str, Any]]:
    """Record a factory-built function's field names explicitly.

    The CLI forwards fields by name; a factory product states
    them as data instead of borrowing a hand-written signature
    through __signature__, so forwarding does not depend on
    inspect honouring a patched attribute.
    """
    function.__spanmark_fields__ = names  # type: ignore[attr-defined]
    return function


def component_register(
    spec: RegisterSpec,
    fields: tuple[FieldSpec, ...],
    *,
    place_key: str | None = "location",
    dated_key: str = "installed_on",
    label: str | None = None,
    check: Callable[[dict[str, Any]], None] | None = None,
) -> Callable[..., dict[str, Any]]:
    """Register function for one component register.

    Every register creation carries actor, bridge, code, a
    place, its own validated fields, an installation day, and
    condition; only the field list differs per register. A
    barrier's place is a side choice among its own fields, so
    it passes no separate place.
    """

    def register(store: Store, **kwargs: Any) -> dict[str, Any]:
        validated = {name: validate(kwargs[name], name) for name, validate in fields}
        if check is not None:
            check(validated)
        values = component_values(
            kwargs["bridge_id"],
            kwargs["code"],
            kwargs["condition"],
            kwargs[place_key] if place_key else None,
            kwargs[dated_key],
            place_key=place_key or "location",
            dated_key=dated_key,
            **validated,
        )
        return create_component(store, spec, values, kwargs["actor"], label=label)

    names = (
        "actor",
        "bridge_id",
        "code",
        *((place_key,) if place_key else ()),
        *(name for name, _validate in fields),
        dated_key,
        "condition",
    )
    return _with_fields(register, names)


def reading_recorder(
    spec: RegisterSpec,
    id_key: str,
    fields: tuple[FieldSpec, ...],
    detail: Callable[[int, dict[str, Any]], str],
    check: Callable[[dict[str, Any]], None] | None = None,
) -> Callable[..., dict[str, Any]]:
    """Reading function for one component register.

    Every reading carries actor, component, day, its own
    validated quantities, and measurer; the audit detail line
    is the register's own wording over the validated values.
    """

    def record(store: Store, **kwargs: Any) -> dict[str, Any]:
        validated = {name: validate(kwargs[name], name) for name, validate in fields}
        if check is not None:
            check(validated)
        values = reading_values(
            id_key,
            kwargs[id_key],
            kwargs["measured_on"],
            kwargs["measured_by"],
            **validated,
        )
        return record_reading(
            store, spec, kwargs[id_key], values, kwargs["actor"], detail(kwargs[id_key], validated)
        )

    names = (
        "actor",
        id_key,
        "measured_on",
        *(name for name, _validate in fields),
        "measured_by",
    )
    return _with_fields(record, names)


def transition_component(
    store: Store,
    table: str,
    component_id: int,
    actor: str,
    status: str,
    entity: str,
    statuses: tuple[str, ...] = COMPONENT_STATUSES,
    transitions: dict[str, tuple[str, ...]] = COMPONENT_TRANSITIONS,
) -> dict[str, Any]:
    """Move one component through its lifecycle, guarded and audited.

    The status word is validated against the register's own status
    set first, so a typo is a validation error listing the real
    choices; the move itself is checked against the transition
    table inside the store transaction. Registers with an extra
    state (a sealed joint) pass their own table. The human label
    in refusal messages is the entity name with spaces.
    """
    require_choice(status, "status", statuses)
    label = entity.replace("_", " ")
    return store.transition_status(table, component_id, status, actor, entity, transitions, label)


def transition_register(
    store: Store,
    spec: RegisterSpec,
    component_id: int,
    actor: str,
    status: str,
    statuses: tuple[str, ...] = COMPONENT_STATUSES,
    transitions: dict[str, tuple[str, ...]] = COMPONENT_TRANSITIONS,
) -> dict[str, Any]:
    """Move one register entry through its lifecycle via its spec.

    The table and audit entity come from the same spec the
    reading writes use, so a register cannot retire entries from
    one table while recording readings against another.
    """
    entity = spec.transition_entity or spec.entity
    return transition_component(
        store, spec.table, component_id, actor, status, entity, statuses, transitions
    )


def list_and_transition(
    spec: RegisterSpec,
    id_key: str,
    statuses: tuple[str, ...] = COMPONENT_STATUSES,
    transitions: dict[str, tuple[str, ...]] = COMPONENT_TRANSITIONS,
) -> tuple[Callable[[Store, int], list[dict[str, Any]]], Callable[..., dict[str, Any]]]:
    """List and retire functions for one register, built once.

    Every register lists its entries on a bridge and retires
    them by id under its own id name (pump_id, gauge_id);
    stating that pair per module repeats the same two bodies
    with only the noun changed. The transition keeps the
    register's id keyword and refuses any other, so callers
    cannot retire by a misspelled name and silently miss.
    """

    def list_entries(store: Store, bridge_id: int) -> list[dict[str, Any]]:
        return store.rows_on_bridge(spec.table, bridge_id)

    def transition_entry(store: Store, *, actor: str, status: str, **ids: int) -> dict[str, Any]:
        if set(ids) != {id_key}:
            raise ValidationError(f"transition requires {id_key}")
        return transition_register(store, spec, ids[id_key], actor, status, statuses, transitions)

    return list_entries, transition_entry


def latest_reading_sql(
    spec: RegisterSpec,
    foreign_key: str,
    columns: tuple[str, ...],
    *,
    bridge_columns: tuple[str, ...] = (),
    reading_date_alias: str = "reading_on",
) -> str:
    """Joined latest-reading query for one component register.

    Every register assessment reads the component row, its bridge
    code, and the newest reading's measured columns; only the
    tables, foreign key, and column names differ, so the join is
    stated once here. A register may also pull extra bridge
    columns (the joint register needs bridge length) and name
    the reading date as its assessment expects. Table and column
    names come from the register's own spec and code, never
    from caller input.
    """
    return _latest_reading_sql(
        spec,
        foreign_key,
        columns,
        bridge_columns=bridge_columns,
        reading_date_alias=reading_date_alias,
        scope="(? IS NULL OR c.id = ?)",
    )


def bridge_latest_reading_sql(
    spec: RegisterSpec,
    foreign_key: str,
    columns: tuple[str, ...],
    *,
    bridge_columns: tuple[str, ...] = (),
    reading_date_alias: str = "reading_on",
) -> str:
    """Latest-reading query for every entry on one bridge.

    Readiness views judge all of a bridge's pumps or gauges
    together; fetching them in one query and assessing in
    memory replaces a list query plus two queries per entry.
    Retired entries are excluded by the in-service filter, so
    a replaced pump cannot fail the whole station view.
    """
    return _latest_reading_sql(
        spec,
        foreign_key,
        columns,
        bridge_columns=bridge_columns,
        reading_date_alias=reading_date_alias,
        scope="c.bridge_id = ?",
    )


def _latest_reading_sql(
    spec: RegisterSpec,
    foreign_key: str,
    columns: tuple[str, ...],
    *,
    bridge_columns: tuple[str, ...],
    reading_date_alias: str,
    scope: str,
) -> str:
    selected = ", ".join(f"r.{column} AS {column}" for column in columns)
    bridge = "".join(f", b.{column} AS {column}" for column in bridge_columns)
    return f"""
SELECT c.*, b.code AS bridge_code{bridge},
       r.measured_on AS {reading_date_alias}, {selected}
FROM {spec.table} c
JOIN bridges b ON b.id = c.bridge_id
LEFT JOIN {spec.readings_table} r ON r.id = (
    SELECT r2.id FROM {spec.readings_table} r2
    WHERE r2.{foreign_key} = c.id
    ORDER BY r2.measured_on DESC, r2.id DESC LIMIT 1
)
WHERE c.status = 'in_service' AND {scope}
ORDER BY b.code, c.code
"""


def assessed_on_bridge(
    store: Store,
    bridge_sql: str,
    assess: Callable[[dict[str, Any], str], dict[str, Any]],
    bridge_id: int,
    as_of: str,
) -> list[dict[str, Any]]:
    """Every in-service entry on one bridge, assessed in one query."""
    return [assess(row, as_of) for row in store.fetch_all(bridge_sql, (bridge_id,))]


def in_service_row(
    store: Store, table: str, component_id: int, latest_sql: str, label: str
) -> dict[str, Any]:
    """The joined latest-reading row for one in-service component.

    Existence and service state are different refusals: a missing
    id is a not-found error from the store, while a retired
    component exists but must not be assessed as if it still
    carried load, so it raises a validation error naming it.
    """
    store.require_row(table, component_id)
    row = store.fetch_one(latest_sql, (component_id, component_id))
    if row is None:
        raise ValidationError(f"{label} is not in service")
    return row


def attention_summary(
    checked_key: str, assessed: list[dict[str, Any]], urgent: list[dict[str, Any]]
) -> dict[str, Any]:
    """Attention answer shape shared by every component register.

    The checked count uses the register's own noun so a reader
    knows what was swept; the urgent items arrive already ranked
    worst-first by the register that knows its own severity.
    """
    return state_result(
        "attention_needed" if urgent else "register_healthy",
        **{checked_key: len(assessed)},
        needing_attention=len(urgent),
        items=urgent,
    )


def assessed_attention(
    rows: list[dict[str, Any]],
    *,
    assess: Callable[[dict[str, Any]], dict[str, Any]],
    checked_key: str,
    healthy_states: tuple[str, ...],
    sort_key: Callable[[dict[str, Any]], tuple[Any, ...]],
) -> dict[str, Any]:
    """Assess every row and rank the urgent ones worst-first.

    Every register's attention sweep is the same three steps over
    its own assessment: judge all in-service rows, drop the
    states that need no action, and rank what remains by the
    severity measure only that register knows. Dated assessments
    bind their day at the call site; undated ones pass directly.
    """
    assessed = [assess(row) for row in rows]
    urgent = [row for row in assessed if row["state"] not in healthy_states]
    urgent.sort(key=sort_key)
    return attention_summary(checked_key, assessed, urgent)


def assessed_identity(row: dict[str, Any], id_key: str, type_key: str) -> dict[str, Any]:
    """Identity block every component assessment starts with.

    Assessments join the bridge code onto the component row; the
    id, bridge, code, type, and condition fields are the same
    shape in each register, so they are built once here and each
    module adds only its own measured state.
    """
    return state_result(
        "component_poor_condition" if int(row["condition"]) <= 2 else "component_identified",
        **{
            id_key: int(row["id"]),
            "bridge_id": int(row["bridge_id"]),
            "bridge_code": row["bridge_code"],
            "code": row["code"],
            type_key: row[type_key],
            "condition": int(row["condition"]),
        },
    )


def attention_by_severity(
    store: Store,
    latest_sql: str,
    assess: Callable[[dict[str, Any]], dict[str, Any]],
    *,
    checked_key: str,
    healthy_states: tuple[str, ...],
    severity_key: str,
    id_key: str,
    absolute: bool = False,
) -> dict[str, Any]:
    """Attention sweep ranked by one severity measure, worst first.

    Undated registers rank by a single measured figure — load
    loss, utilisation, settlement — with the entry id breaking
    ties. Settlement is signed, so its register ranks by
    magnitude; the rest rank by the figure itself. A missing
    reading ranks as zero severity rather than inventing one.
    """

    def severity(row: dict[str, Any]) -> float:
        value = float(row[severity_key] or 0.0)
        return abs(value) if absolute else value

    return assessed_attention(
        store.fetch_all(latest_sql, (None, None)),
        assess=assess,
        checked_key=checked_key,
        healthy_states=healthy_states,
        sort_key=lambda row: (-severity(row), int(row[id_key])),
    )


def attention_on(
    store: Store,
    latest_sql: str,
    assess: Callable[[dict[str, Any], str], dict[str, Any]],
    as_of: str,
    *,
    checked_key: str,
    healthy_states: tuple[str, ...],
    sort_key: Callable[[dict[str, Any]], tuple[Any, ...]],
) -> dict[str, Any]:
    """Attention sweep over a register's latest-reading rows on a day.

    Dated registers all fetch their latest rows and bind the
    assessment day the same way; only the ranking is their own.
    """
    return assessed_attention(
        store.fetch_all(latest_sql, (None, None)),
        assess=lambda row: assess(row, as_of),
        checked_key=checked_key,
        healthy_states=healthy_states,
        sort_key=sort_key,
    )


def assessment_on(
    store: Store,
    spec: RegisterSpec,
    latest_sql: str,
    assess: Callable[[dict[str, Any], str], dict[str, Any]],
    component_id: int,
    as_of: str,
) -> dict[str, Any]:
    """One dated assessment, refusing retired components by label."""
    row = in_service_row(store, spec.table, component_id, latest_sql, spec.label)
    return assess(row, as_of)


def dated_attention(
    store: Store,
    latest_sql: str,
    assess: Callable[[dict[str, Any], str], dict[str, Any]],
    as_of: str,
    *,
    checked_key: str,
    healthy_states: tuple[str, ...],
    margin_key: str,
    id_key: str,
) -> dict[str, Any]:
    """Attention sweep ranked worst margin first, id as tiebreak.

    Every dated register ranks its urgent rows by the margin
    only it can compute; the sweep, the healthy-state filter,
    and the tiebreak are the same judgement in each.
    """
    return attention_on(
        store,
        latest_sql,
        assess,
        as_of,
        checked_key=checked_key,
        healthy_states=healthy_states,
        sort_key=lambda row: (margin_or_zero(row, margin_key), int(row[id_key])),
    )


def margin_or_zero(row: dict[str, Any], margin_key: str) -> float:
    """Severity margin for attention ranking, zero when unmeasured.

    Attention sweeps rank worst margin first; a register with no
    reading has no margin, and ranking it at zero keeps it behind
    every measured failure without inventing a severity for it.
    """
    margin = row[margin_key]
    return float(margin) if margin is not None else 0.0


def life_fields(age_years: float, design_life_years: int) -> dict[str, Any]:
    """Age and remaining-life fields every dated assessment reports.

    Registers state design life in whole years and age from the
    installation day; the rounding and the subtraction are the
    same judgement in each, so they are made once here.
    """
    remaining = round(design_life_years - age_years, 2)
    return {
        "life_state": "design_life_exceeded" if remaining < 0 else "within_design_life",
        "age_years": round(age_years, 2),
        "remaining_life_years": remaining,
    }


def assessed_fields(
    row: dict[str, Any],
    age_years: float,
    design_life_years: int,
    state: str,
    measured: dict[str, Any],
) -> dict[str, Any]:
    """Measured fields plus the frame every dated assessment shares.

    Location, remaining life, reading day, and state mean the
    same thing in each register; the measured values between
    them are the register's own judgement and arrive as a dict.
    """
    return state_result(
        state,
        location=row["location"],
        **measured,
        **life_fields(age_years, design_life_years),
        reading_on=row["reading_on"],
    )


def identity_result(
    row: dict[str, Any], id_key: str, type_key: str, measured: dict[str, Any]
) -> dict[str, Any]:
    """Identity block plus the register's own measured fields."""
    return {**assessed_identity(row, id_key, type_key), **measured}


def assessed_result(
    row: dict[str, Any],
    id_key: str,
    type_key: str,
    age_years: float,
    design_life_years: int,
    state: str,
    measured: dict[str, Any],
) -> dict[str, Any]:
    """Whole dated assessment: identity, measured fields, shared frame.

    Registers differ only in their measured values and the
    state those values earn; assembling identity and frame
    around them is one judgement, made here once.
    """
    return identity_result(
        row,
        id_key,
        type_key,
        assessed_fields(row, age_years, design_life_years, state, measured),
    )


def age_years_on(row: dict[str, Any], as_of: str, start_field: str) -> float:
    """Age of one register entry on a stated day, in years.

    Assessments judge remaining life from the day the entry was
    installed or laid, so the day count and its year length are
    stated once rather than re-derived per register.
    """
    start = parse_date(str(row[start_field]), start_field)
    day = parse_date(as_of, "as_of")
    return (day - start).days / DAYS_PER_YEAR


def fleet_verdicts(
    store: Store,
    as_of: str,
    check: Any,
    *,
    skip_verdict: str,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Per-bridge verdict rows, with skipped bridges named apart.

    Fleet views judge every bridge the same way and differ only
    in the check and which verdict means "not applicable here";
    the sweep and its ordering live here once.
    """
    rows: list[dict[str, Any]] = []
    skipped: list[str] = []
    for bridge in store.fetch_all("SELECT id, code FROM bridges ORDER BY code"):
        verdict = check(store, int(bridge["id"]), as_of=as_of)
        if verdict["verdict"] == skip_verdict:
            skipped.append(str(bridge["code"]))
        else:
            rows.append({"bridge_code": bridge["code"], **verdict})
    return rows, skipped


def fleet_assessed_verdicts(
    store: Store,
    latest_sql: str,
    assess: Callable[[dict[str, Any], str], dict[str, Any]],
    as_of: str,
    verdict_of: Callable[[int, list[dict[str, Any]], str], dict[str, Any]],
    *,
    skip_verdict: str,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Fleet verdicts from one latest-reading sweep, grouped by bridge.

    The per-bridge check in fleet_verdicts costs a query per
    bridge; registers whose verdict is pure judgement over
    assessed entries fetch every entry once, group by bridge,
    and judge in memory. Two queries total, however large the
    fleet, and bridges with no entries still named as skipped.
    """
    grouped: dict[int, list[dict[str, Any]]] = {}
    for row in store.fetch_all(latest_sql, (None, None)):
        grouped.setdefault(int(row["bridge_id"]), []).append(assess(row, as_of))
    rows: list[dict[str, Any]] = []
    skipped: list[str] = []
    for bridge in store.fetch_all("SELECT id, code FROM bridges ORDER BY code"):
        bridge_id = int(bridge["id"])
        verdict = verdict_of(bridge_id, grouped.get(bridge_id, []), as_of)
        if verdict["verdict"] == skip_verdict:
            skipped.append(str(bridge["code"]))
        else:
            rows.append({"bridge_code": bridge["code"], **verdict})
    return rows, skipped


def verdict_codes(rows: list[dict[str, Any]], verdict: str) -> list[str]:
    return [str(row["bridge_code"]) for row in rows if row["verdict"] == verdict]


def code_state_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Code and state of each assessed row, for readiness lists.

    Readiness views name the units behind a verdict by
    code and state alone; building that pair once keeps
    every register's warning list the same shape.
    """
    return [{"code": row["code"], "state": row["state"]} for row in rows]


def fleet_verdict_summary(
    as_of: str,
    rows: list[dict[str, Any]],
    *,
    counted_verdict: str,
    listed_verdicts: tuple[str, ...],
    without_key: str,
    without: list[str],
    alarm_verdict: str,
    alarm_state: str,
    calm_state: str,
) -> dict[str, Any]:
    """Fleet readiness answer shape shared by verdict registers.

    Every fleet view counts its good verdict, lists the
    bridges in each bad one by code, and names the bridges
    the check did not apply to; only the vocabulary and
    which verdict alarms differ, so those arrive as data
    and the assembly is made once here.
    """
    fields: dict[str, Any] = {
        "as_of": as_of,
        "bridges_checked": len(rows),
        counted_verdict: len(verdict_codes(rows, counted_verdict)),
    }
    for verdict in listed_verdicts:
        fields[verdict] = verdict_codes(rows, verdict)
    fields[without_key] = without
    fields["bridges"] = rows
    alarm = bool(fields.get(alarm_verdict))
    return state_result(alarm_state if alarm else calm_state, **fields)


def dated_views(
    spec: RegisterSpec,
    latest_sql: str,
    assess: Callable[[dict[str, Any], str], dict[str, Any]],
    *,
    id_key: str,
    checked_key: str,
    healthy_states: tuple[str, ...],
    margin_key: str,
    failed_states: tuple[str, ...],
    summary_key: str,
    due_key: str = "renewal_due_on",
    cents_key: str = "renewal_cents",
    cost_field: str = "renewal_cost_cents",
    sort_key: Callable[[dict[str, Any]], tuple[Any, ...]] | None = None,
    cost_cents: Callable[[dict[str, Any]], int] | None = None,
    start_field: str = "installed_on",
    life_field: str = "design_life_years",
) -> tuple[
    Callable[..., dict[str, Any]],
    Callable[..., dict[str, Any]],
    Callable[..., dict[str, Any]],
]:
    """Assessment, attention, and renewal views for one register.

    Dated registers differ in their measured judgement, which
    stays in the module's own assess function; the three views
    around it — one entry judged, the fleet swept worst-first,
    renewals costed by year — are the same shape in each, so
    they are built here from the register's own keys and
    states instead of restated per module.
    """

    def assessment(store: Store, component_id: int, *, as_of: str) -> dict[str, Any]:
        return assessment_on(store, spec, latest_sql, assess, component_id, as_of)

    def attention(store: Store, *, as_of: str) -> dict[str, Any]:
        if sort_key is not None:
            return attention_on(
                store,
                latest_sql,
                assess,
                as_of,
                checked_key=checked_key,
                healthy_states=healthy_states,
                sort_key=sort_key,
            )
        return dated_attention(
            store,
            latest_sql,
            assess,
            as_of,
            checked_key=checked_key,
            healthy_states=healthy_states,
            margin_key=margin_key,
            id_key=id_key,
        )

    def renewal(store: Store, *, as_of: str, horizon_years: int = 10) -> dict[str, Any]:
        if cost_cents is not None:
            return planning.register_programme(
                store.fetch_all(latest_sql, (None, None)),
                as_of=as_of,
                horizon_years=horizon_years,
                assess=assess,
                failed_states=failed_states,
                start_field=start_field,
                life_field=life_field,
                due_key=due_key,
                cents_key=cents_key,
                cost_cents=cost_cents,
                id_key=id_key,
                summary_key=summary_key,
            )
        return planning.renewal_programme_for(
            store,
            latest_sql,
            as_of=as_of,
            horizon_years=horizon_years,
            assess=assess,
            failed_states=failed_states,
            due_key=due_key,
            cents_key=cents_key,
            cost_field=cost_field,
            id_key=id_key,
            summary_key=summary_key,
        )

    return assessment, attention, renewal


def due_views(
    spec: RegisterSpec,
    latest_sql: str,
    assess: Callable[[dict[str, Any], str], dict[str, Any]],
    *,
    remaining_key: str,
    due_key: str,
    cents_key: str,
    summary_key: str,
) -> tuple[
    Callable[..., dict[str, Any]],
    Callable[..., dict[str, Any]],
]:
    """Assessment and due programme for a remaining-days register.

    Bearings and cathodic anodes judge by days left rather than
    design-life years: one entry assessed on its latest reading,
    and the fleet costed by the year each entry falls due.
    """

    def assessment(store: Store, component_id: int, *, as_of: str) -> dict[str, Any]:
        row = in_service_row(store, spec.table, component_id, latest_sql, spec.label)
        return assess(row, as_of)

    def programme(store: Store, *, as_of: str, horizon_years: int = 10) -> dict[str, Any]:
        rows = store.fetch_all(latest_sql, (None, None))
        return planning.due_programme(
            [assess(row, as_of) for row in rows],
            as_of=as_of,
            horizon_years=horizon_years,
            remaining_key=remaining_key,
            due_key=due_key,
            cents_key=cents_key,
            summary_key=summary_key,
        )

    return assessment, programme
