"""Which charger variant is connected, and the controls only one of them has.

Two different chargers are sold under the SolarEdge name (see README):

- `ONE_EV` (firmware 04.00.xx): `ena` and `setenergy` are acknowledged but do
  not stop a session (maintainer, #10, #12).
- KEBA `KC-P30-...` (P30 firmware): `ena 0` stops the charge, `ena 1` allows
  it again (#5, #12); `setenergy` ends the charge when the target is reached
  and leaves `Enable user` at 0 until `ena 1` (#5).

So the "Charging Enabled" switch and the energy target are only created when
report 1 shows a KC-P30 product. Kept free of Home Assistant imports so it can
be unit-tested on its own.
"""
from __future__ import annotations

from typing import Any, Callable, Iterable

P30_PRODUCT_PREFIX = "KC-P30"


def has_p30_controls(product: str | None) -> bool:
    """True for a KEBA KC-P30, on which ena / setenergy were verified."""
    return isinstance(product, str) and product.startswith(P30_PRODUCT_PREFIX)


def add_p30_entities(
    coordinator: Any,
    entry: Any,
    async_add_entities: Callable[[Iterable[Any]], None],
    build: Callable[[], Iterable[Any]],
) -> None:
    """Add the P30-only entities once the product is known.

    report 1 is best-effort, so the product can still be empty right after
    setup. In that case wait for the first poll that has it, then add the
    entities (or not) exactly once.
    """

    def known_and_handled() -> bool:
        product = (coordinator.data or {}).get("product") or ""
        if not product:
            return False
        if has_p30_controls(product):
            async_add_entities(build())
        return True

    if known_and_handled():
        return

    unsub: Callable[[], None] | None = None

    def on_update() -> None:
        nonlocal unsub
        if unsub is not None and known_and_handled():
            unsub()
            unsub = None

    def on_unload() -> None:
        nonlocal unsub
        if unsub is not None:
            unsub()
            unsub = None

    unsub = coordinator.async_add_listener(on_update)
    entry.async_on_unload(on_unload)


def energy_target_01wh(kwh: float) -> int:
    """kWh -> setenergy units (0.1 Wh); 10 kWh = 100000 (KEBA guide 4.2.7)."""
    return round(kwh * 10000)


def energy_target_kwh(value_01wh: int | None) -> float | None:
    """report 2 "Setenergy" (0.1 Wh) -> kWh."""
    if value_01wh is None:
        return None
    return round(value_01wh / 10000, 2)
