"""Maintenance materials stock with movements against work orders.

Stock is a balance maintained inside the same transaction as each
movement; issuing more than the balance is refused rather than
letting stock go negative and hiding a recording error.
"""

from __future__ import annotations

import sqlite3
from typing import Any

from spanmark.errors import ConflictError, ValidationError
from spanmark.store import Store
from spanmark.validation import (
    optional_text,
    parse_date,
    require_cents,
    require_choice,
    require_code,
    require_text,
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
    if reorder_level < 0:
        raise ValidationError("reorder_level must not be negative")
    values: dict[str, Any] = {
        "code": require_code(code),
        "name": require_text(name, "name"),
        "unit": require_choice(unit, "unit", MATERIAL_UNITS),
        "stock": 0.0,
        "reorder_level": reorder_level,
        "unit_cost_cents": require_cents(unit_cost_cents, "unit_cost_cents"),
    }
    with store.transaction():
        try:
            material_id = store.insert("materials", values)
        except sqlite3.IntegrityError:
            raise ConflictError(f"material code {values['code']} already exists") from None
        store.audit(actor, "create", "material", material_id, str(values["code"]))
        return store.require_row("materials", material_id, "material")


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
    if quantity == 0:
        raise ValidationError("quantity must not be zero")
    day = parse_date(moved_on, "moved_on").isoformat()
    with store.transaction():
        material = store.require_row("materials", material_id, "material")
        if work_order_id is not None:
            store.require_row("work_orders", work_order_id, "work order")
        new_stock = float(material["stock"]) + quantity
        if new_stock < -1e-9:
            raise ValidationError(
                f"insufficient stock: {material['stock']} {material['unit']} on hand"
            )
        move_id = store.insert(
            "material_moves",
            {
                "material_id": material_id,
                "work_order_id": work_order_id,
                "quantity": quantity,
                "moved_on": day,
                "note": optional_text(note, "note", max_length=300),
            },
        )
        store.conn.execute(
            "UPDATE materials SET stock = ? WHERE id = ?", (round(new_stock, 6), material_id)
        )
        store.audit(actor, "move", "material", material_id, f"{quantity:+g}")
        return store.require_row("material_moves", move_id, "material move")


def list_materials(store: Store, *, low_only: bool = False) -> list[dict[str, Any]]:
    return store.fetch_all(
        "SELECT *, ROUND(stock * unit_cost_cents) AS stock_value_cents "
        "FROM materials WHERE (? = 0 OR stock <= reorder_level) ORDER BY code",
        (1 if low_only else 0,),
    )


def material_history(store: Store, material_id: int) -> list[dict[str, Any]]:
    store.require_row("materials", material_id, "material")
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
