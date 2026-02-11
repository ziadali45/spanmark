"""Maintenance materials stock with movements against work orders.

Stock is a balance maintained inside the same transaction as each
movement; issuing more than the balance is refused rather than
letting stock go negative and hiding a recording error.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.store import Store
from spanmark.validation import (
    optional_text,
    parse_date,
    require_above,
    require_cents,
    require_choice,
    require_code,
    require_finite_range,
    require_text,
    rows_with_state,
)

MATERIAL_UNITS = ("each", "kg", "t", "m", "m2", "m3", "litre", "bag")


def create_material(
    store: Store,
    *,
    actor: str,
    code: str,
    name: str,
    unit: str,
    reorder_level: float = 0.0,
    unit_cost_cents: int = 0,
) -> dict[str, Any]:
    level = require_finite_range(reorder_level, "reorder_level", 0.0, 1e9)
    values: dict[str, Any] = {
        "code": require_code(code),
        "name": require_text(name, "name"),
        "unit": require_choice(unit, "unit", MATERIAL_UNITS),
        "stock": 0.0,
        "reorder_level": level,
        "unit_cost_cents": require_cents(unit_cost_cents, "unit_cost_cents"),
    }
    with store.transaction():
        conflict = f"material code {values['code']} already exists"
        return store.create_unique("materials", values, actor, "material", conflict=conflict)


def move_material(
    store: Store,
    *,
    actor: str,
    material_id: int,
    quantity: float,
    moved_on: str,
    work_order_id: int | None = None,
    note: str = "",
) -> dict[str, Any]:
    """Positive quantity receives stock; negative issues it."""
    amount = require_finite_range(quantity, "quantity", -1e9, 1e9)
    require_above(abs(amount), "quantity magnitude", 0, "zero")
    day = parse_date(moved_on, "moved_on").isoformat()
    with store.transaction():
        material = store.require_row("materials", material_id)
        if work_order_id is not None:
            store.require_row("work_orders", work_order_id)
        new_stock = float(material["stock"]) + amount
        if new_stock < -1e-9:
            raise ValidationError(
                f"insufficient stock: {material['stock']} {material['unit']} on hand"
            )
        move_id = store.insert(
            "material_moves",
            {
                "material_id": material_id,
                "work_order_id": work_order_id,
                "quantity": amount,
                "moved_on": day,
                "note": optional_text(note, "note", max_length=300),
            },
        )
        store.execute(
            "UPDATE materials SET stock = ? WHERE id = ?", (round(new_stock, 6), material_id)
        )
        store.audit(actor, "move", "material", material_id, f"{quantity:+g}")
        return store.require_row("material_moves", move_id)


def list_materials(store: Store, *, low_only: bool = False) -> list[dict[str, Any]]:
    return rows_with_state(
        store.fetch_all(
            "SELECT *, ROUND(stock * unit_cost_cents) AS stock_value_cents "
            "FROM materials WHERE (? = 0 OR stock <= reorder_level) ORDER BY code",
            (1 if low_only else 0,),
        ),
        lambda row: "material_low" if row["stock"] <= row["reorder_level"] else "material_stocked",
    )


def material_history(store: Store, material_id: int) -> list[dict[str, Any]]:
    store.require_row("materials", material_id)
    return store.fetch_all(
        "SELECT m.*, w.code AS work_code FROM material_moves m "
        "LEFT JOIN work_orders w ON w.id = m.work_order_id "
        "WHERE m.material_id = ? ORDER BY m.moved_on, m.id",
        (material_id,),
    )


def stock_value(store: Store) -> dict[str, Any]:
    row = store.fetch_one(
        "SELECT COUNT(*) AS materials, "
        "COALESCE(SUM(stock * unit_cost_cents), 0) AS value_cents, "
        "SUM(stock <= reorder_level) AS low_count FROM materials"
    )
    return row or {"materials": 0, "value_cents": 0, "low_count": 0}
