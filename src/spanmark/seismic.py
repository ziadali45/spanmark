"""Seismic devices: dampers, restrainers, and displacement capacity.

Seismic hardware only earns its keep on the worst day of the
bridge's life, which is exactly why its capacity must be checked
against measured movement rather than assumed. Each device states
the displacement it was designed to absorb, the force it can
carry, and the gap that must close before it engages, so a reading
after an earthquake or a thermal cycle can be judged as a fraction
of design instead of a raw number in a logbook.
"""

from __future__ import annotations

from typing import Any

from spanmark.registers import component_values, reading_values, transition_component
from spanmark.store import Store
from spanmark.validation import (
    parse_date,
    require_choice,
    require_finite_range,
    require_positive,
    require_text,
)

DEVICE_TYPES = (
    "viscous_damper",
    "friction_damper",
    "restrainer_cable",
    "shear_key",
    "lock_up_device",
)
# Utilisation at or above which a device has used most of its
# design travel or force and needs inspection before the next event.
HIGH_UTILISATION = 0.8


def register_device(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    location: str,
    device_type: str,
    design_displacement_mm: float,
    force_capacity_kn: float,
    gap_mm: float,
    installed_on: str,
    condition: int,
) -> dict[str, Any]:
    values = component_values(
        bridge_id,
        code,
        condition,
        location=require_text(location, "location"),
        device_type=require_choice(device_type, "device_type", DEVICE_TYPES),
        design_displacement_mm=require_positive(
            design_displacement_mm, "design_displacement_mm", max_value=5000.0
        ),
        force_capacity_kn=require_positive(
            force_capacity_kn, "force_capacity_kn", max_value=100_000.0
        ),
        gap_mm=require_finite_range(gap_mm, "gap_mm", 0.0, 1000.0),
        installed_on=parse_date(installed_on, "installed_on").isoformat(),
    )
    return store.create_on_bridge(
        "seismic_devices", values, actor, "seismic_device", label="seismic device"
    )


def record_movement(
    store: Store,
    *,
    actor: str,
    device_id: int,
    measured_on: str,
    displacement_mm: float,
    force_kn: float,
    measured_by: str,
) -> dict[str, Any]:
    displacement_mm = require_finite_range(displacement_mm, "displacement_mm", -5000.0, 5000.0)
    force_kn = require_finite_range(force_kn, "force_kn", 0.0, 100_000.0)
    values = reading_values(
        "device_id",
        device_id,
        measured_on,
        measured_by,
        displacement_mm=float(displacement_mm),
        force_kn=float(force_kn),
    )
    detail = f"device {device_id} moved {displacement_mm:g} mm at {force_kn:g} kN"
    return store.create_reading(
        "seismic_devices",
        device_id,
        "seismic device",
        "seismic_readings",
        values,
        actor,
        "seismic_device",
        detail,
        "reading",
    )


def list_devices(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("seismic_devices", bridge_id)


def transition_device(store: Store, *, actor: str, device_id: int, status: str) -> dict[str, Any]:
    """Retire a seismic device as replaced or removed; no return.

    A device that has absorbed a design event is replaced and
    registered fresh, so its movement history stays with the unit
    that actually took the load.
    """
    return transition_component(
        store, "seismic_devices", device_id, actor, status, "seismic_device"
    )
