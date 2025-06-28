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

from spanmark import registers
from spanmark.store import Store
from spanmark.validation import first_failure_state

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
_SPEC = registers.RegisterSpec("seismic_devices", "seismic_readings", "seismic device")


register_device = registers.component_register(
    _SPEC,
    (
        ("device_type", registers.choice_field(DEVICE_TYPES)),
        ("design_displacement_mm", registers.positive_field(5000.0)),
        ("force_capacity_kn", registers.positive_field(100_000.0)),
        ("gap_mm", registers.finite_field(0.0, 1000.0)),
    ),
)

record_movement = registers.reading_recorder(
    _SPEC,
    "device_id",
    (
        ("displacement_mm", registers.finite_field(-5000.0, 5000.0)),
        ("force_kn", registers.finite_field(0.0, 100_000.0)),
    ),
    lambda did, v: f"device {did} moved {v['displacement_mm']:g} mm at {v['force_kn']:g} kN",
)


# A device that absorbed a design event is replaced fresh, so
# movement history stays with the unit that took the load.
list_devices, transition_device = registers.list_and_transition(_SPEC, "device_id")


_LATEST_MOVEMENT_SQL = registers.latest_reading_sql(
    _SPEC, "device_id", ("displacement_mm", "force_kn")
)


def _assess(row: dict[str, Any]) -> dict[str, Any]:
    design = float(row["design_displacement_mm"])
    capacity = float(row["force_capacity_kn"])
    displacement = float(row["displacement_mm"]) if row["displacement_mm"] is not None else None
    force = float(row["force_kn"]) if row["force_kn"] is not None else None
    if displacement is None or force is None:
        state = "no_reading"
        utilisation = None
    else:
        utilisation = max(abs(displacement) / design, force / capacity)
        state = first_failure_state(
            (utilisation > 1.0, "over_capacity"),
            (utilisation >= HIGH_UTILISATION, "high_utilisation"),
            (abs(displacement) > float(row["gap_mm"]), "engaged"),
            ok_state="within_gap",
        )
    return registers.identity_result(
        row,
        "device_id",
        "device_type",
        {
            "location": row["location"],
            "design_displacement_mm": design,
            "force_capacity_kn": capacity,
            "gap_mm": float(row["gap_mm"]),
            "latest_displacement_mm": displacement,
            "latest_force_kn": force,
            "utilisation": round(utilisation, 3) if utilisation is not None else None,
            "remaining_travel_mm": (
                round(design - abs(displacement), 1) if displacement is not None else None
            ),
            "state": state,
        },
    )


def device_assessment(store: Store, device_id: int) -> dict[str, Any]:
    row = registers.in_service_row(
        store, "seismic_devices", device_id, _LATEST_MOVEMENT_SQL, "seismic device"
    )
    return _assess(row)


def seismic_attention(store: Store) -> dict[str, Any]:
    """Devices at or beyond most of their design capacity, worst first."""
    rows = store.fetch_all(_LATEST_MOVEMENT_SQL, (None, None))
    assessed = [_assess(row) for row in rows]
    urgent = [row for row in assessed if row["state"] in ("over_capacity", "high_utilisation")]
    urgent.sort(key=lambda row: (-float(row["utilisation"]), int(row["device_id"])))
    return registers.attention_summary("devices_checked", assessed, urgent)
