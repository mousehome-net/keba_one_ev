"""Switch platform for the SE One EV Charger integration.

Provides the "Charging Enabled" switch, only on KEBA KC-P30 chargers
(see variant.py):
  ena 0  ->  stop charging; the device stays disabled until ena 1, a reboot
             or a failsafe timeout (KEBA guide 4.3.1)
  ena 1  ->  allow charging again

The state follows "Enable user" in report 2. It also turns off when an energy
target (setenergy) has been reached (#5), and ena 1 then allows charging again.

Verified on two KC-P30 units (#5, #12): ena 0 stops the charge. After ena 1
some cars do not resume on their own (a Tesla outside its charging schedule
treated it like an unplug, #12). For a pause that keeps the session open,
lower the charging current instead.
"""
from __future__ import annotations

import asyncio

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import KebaCoordinator
from .variant import add_p30_entities

# KEBA guide 4.3.1: ena 0 takes about 1 s, no other command for 2 s after it
_ENA_SETTLE_S = 2.0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Create the charging switch, on KC-P30 chargers only."""
    coordinator: KebaCoordinator = hass.data[DOMAIN][entry.entry_id]
    add_p30_entities(
        coordinator, entry, async_add_entities,
        lambda: [KebaChargingSwitch(coordinator, entry)],
    )


class KebaChargingSwitch(CoordinatorEntity[KebaCoordinator], SwitchEntity):
    """Switch that allows or stops charging (ena 1 / ena 0)."""

    _attr_has_entity_name = True
    _attr_translation_key = "charging_enabled"
    _attr_icon = "mdi:ev-plug-type2"

    def __init__(self, coordinator: KebaCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_charging_enabled"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
        }

    @property
    def is_on(self) -> bool | None:
        """True while the user enable flag (Enable user) is set."""
        data = self.coordinator.data
        if data is None:
            return None
        return bool(data.get("enable_user"))

    async def async_turn_on(self, **kwargs) -> None:
        """Allow charging (ena 1)."""
        await self.hass.async_add_executor_job(self.coordinator.send_command, "ena 1")
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs) -> None:
        """Stop charging (ena 0)."""
        await self.hass.async_add_executor_job(self.coordinator.send_command, "ena 0")
        await asyncio.sleep(_ENA_SETTLE_S)
        await self.coordinator.async_request_refresh()
