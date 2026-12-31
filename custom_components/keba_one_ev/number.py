"""Number platform for the SE One EV Charger integration.

Provides:
  - charging_current: charging current from 6 A up to the hardware limit
    reported by the charger (Curr HW), command: curr <mA>
  - charging_energy_target: energy limit for the running session in kWh
    (0 = no limit), command: setenergy <0.1 Wh>. Only on KEBA KC-P30
    chargers (see variant.py): on the ONE_EV it only interrupts charging for
    a few seconds (#12), on a KC-P30 it ends the charge when the target is
    reached (#5).
"""
from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfElectricCurrent, UnitOfEnergy
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, KEBA_MIN_CURRENT_MA
from .limits import clamp_current_ma, max_current_ma
from .coordinator import KebaCoordinator
from .variant import add_p30_entities, energy_target_01wh, energy_target_kwh


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Create number entities for this config entry."""
    coordinator: KebaCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([KebaCurrentNumber(coordinator, entry)])
    add_p30_entities(
        coordinator, entry, async_add_entities,
        lambda: [KebaEnergyTargetNumber(coordinator, entry)],
    )


class KebaCurrentNumber(CoordinatorEntity[KebaCoordinator], NumberEntity):
    """Slider to set the EV charging current (6 A up to Curr HW)."""

    _attr_has_entity_name = True
    _attr_translation_key = "charging_current"
    _attr_icon = "mdi:current-ac"
    _attr_native_min_value = KEBA_MIN_CURRENT_MA / 1000   # 6 A
    _attr_native_step = 1.0                               # 1 A steps
    _attr_native_unit_of_measurement = UnitOfElectricCurrent.AMPERE
    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator: KebaCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_charging_current"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
        }

    def _curr_hw_ma(self) -> int | None:
        data = self.coordinator.data
        return data.get("curr_hw_ma") if data else None

    @property
    def native_max_value(self) -> float:
        """Hardware limit of this installation (Curr HW), 16 A if unknown."""
        return max_current_ma(self._curr_hw_ma()) / 1000

    @property
    def native_value(self) -> float | None:
        """Return the user-set charging limit in amperes.

        Shown capped at the hardware limit, which is what the charger offers
        anyway (the KEBA default for Curr user is 63000 mA).
        """
        data = self.coordinator.data
        if data is None:
            return None
        curr_user = data.get("curr_user_ma", 0)
        return round(min(curr_user, max_current_ma(self._curr_hw_ma())) / 1000, 1)

    async def async_set_native_value(self, value: float) -> None:
        """Send the new current limit to the charger (curr <mA>)."""
        current_ma = clamp_current_ma(int(value * 1000), self._curr_hw_ma())
        await self.hass.async_add_executor_job(
            self.coordinator.send_command, f"curr {current_ma}"
        )
        await self.coordinator.async_request_refresh()


class KebaEnergyTargetNumber(CoordinatorEntity[KebaCoordinator], NumberEntity):
    """Energy limit for the running session (setenergy), KC-P30 only.

    KEBA guide 4.2.7: when E pres reaches the target the charge stops and the
    device is disabled like ena 0, so the "Charging Enabled" switch turns off
    and ena 1 allows charging again (setenergy 0 alone does not, #5). The
    target is reset when the plug is pulled; it is compared with E pres of the
    current session, so set it during a session.
    """

    _attr_has_entity_name = True
    _attr_translation_key = "charging_energy_target"
    _attr_icon = "mdi:battery-charging-high"
    _attr_native_min_value = 0.0     # 0 = no limit
    _attr_native_max_value = 100.0
    _attr_native_step = 0.1
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_mode = NumberMode.BOX

    def __init__(self, coordinator: KebaCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_set_energy"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
        }

    @property
    def native_value(self) -> float | None:
        """Current target in kWh from report 2 (0 = no limit)."""
        data = self.coordinator.data
        if data is None:
            return None
        return energy_target_kwh(data.get("setenergy"))

    async def async_set_native_value(self, value: float) -> None:
        """Send the target to the charger (setenergy <0.1 Wh>)."""
        await self.hass.async_add_executor_job(
            self.coordinator.send_command, f"setenergy {energy_target_01wh(value)}"
        )
        await self.coordinator.async_request_refresh()
