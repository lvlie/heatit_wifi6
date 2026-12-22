"""Climate platform for the Heatit WiFi6 thermostat."""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.climate import (
    ATTR_HVAC_MODE,
    ATTR_TEMPERATURE,
    PRESET_ECO,
    PRESET_NONE,
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.const import CONF_NAME, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import HeatitWiFi6ConfigEntry, HeatitWiFi6Coordinator
from .entity import HeatitWiFi6Entity

_LOGGER = logging.getLogger(__name__)

# Send commands to the thermostat one at a time.
PARALLEL_UPDATES = 1

OPERATING_MODE_OFF = 0
OPERATING_MODE_HEAT = 1
OPERATING_MODE_COOL = 2
OPERATING_MODE_ECO = 3

SETPOINT_BY_OPERATING_MODE = {
    OPERATING_MODE_HEAT: "heatingSetpoint",
    OPERATING_MODE_COOL: "coolingSetpoint",
    OPERATING_MODE_ECO: "ecoSetpoint",
}

OPERATING_MODE_BY_HVAC_MODE = {
    HVACMode.OFF: OPERATING_MODE_OFF,
    HVACMode.HEAT: OPERATING_MODE_HEAT,
    HVACMode.COOL: OPERATING_MODE_COOL,
}

# The thermostat silently lowers or raises a setpoint outside these limits. Only
# sensor modes that use a single sensor are listed. In the combined modes the
# floor limit guards the floor, and may not apply to the setpoint.
LIMITS_BY_SENSOR_MODE = {
    0: ("floorMinimumTemperatureLimit", "floorMaximumTemperatureLimit"),
    1: ("internalMinimumTemperatureLimit", "internalMaximumTemperatureLimit"),
    3: ("externalMinimumTemperatureLimit", "externalMaximumTemperatureLimit"),
}
DEFAULT_LIMITS = (5.0, 40.0)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HeatitWiFi6ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Heatit WiFi6 climate entity from a config entry."""
    name = entry.data[CONF_NAME]
    async_add_entities([HeatitWiFi6Thermostat(entry.runtime_data, name)])
    _LOGGER.info(
        "Heatit WiFi6 climate entity for %s added to the list of entities", name
    )


class HeatitWiFi6Thermostat(HeatitWiFi6Entity, ClimateEntity):
    """Representation of a Heatit WiFi6 thermostat."""

    _attr_name = None
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_supported_features = (
        ClimateEntityFeature.TURN_OFF
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.PRESET_MODE
    )
    _attr_hvac_modes = [HVACMode.OFF, HVACMode.HEAT, HVACMode.COOL]
    _attr_preset_modes = [PRESET_NONE, PRESET_ECO]
    _attr_target_temperature_step = 0.5

    def __init__(self, coordinator: HeatitWiFi6Coordinator, device_name: str) -> None:
        """Initialize the thermostat entity."""
        super().__init__(coordinator, device_name)
        self._attr_unique_id = f"heatit_wifi6_{self._device_id}"

    def _parameters(self) -> dict[str, Any]:
        data = self.coordinator.data or {}
        return data.get("parameters") or {}

    @property
    def native_current_temperature(self) -> float | None:
        """Return current temperature, picked according to active sensor mode."""
        data = self.coordinator.data
        if not data:
            return None
        sensor_mode = self._parameters().get("sensorMode")
        if sensor_mode == 0:
            return data.get("floorTemperature")
        if sensor_mode in (3, 4):
            return data.get("externalTemperature")
        return data.get("internalTemperature")

    @property
    def native_target_temperature(self) -> float | None:
        """Return the setpoint of the active mode, or of heating while off."""
        params = self._parameters()
        return params.get(
            SETPOINT_BY_OPERATING_MODE.get(
                params.get("operatingMode"), "heatingSetpoint"
            )
        )

    def _limit(self, index: int) -> float:
        """Return the lower (0) or upper (1) limit for the setpoint."""
        params = self._parameters()
        keys = LIMITS_BY_SENSOR_MODE.get(params.get("sensorMode"))
        value = params.get(keys[index]) if keys else None
        return DEFAULT_LIMITS[index] if value is None else value

    @property
    def min_temp(self) -> float:
        """Return the lowest setpoint the thermostat accepts."""
        return self._limit(0)

    @property
    def max_temp(self) -> float:
        """Return the highest setpoint the thermostat accepts."""
        return self._limit(1)

    @property
    def hvac_mode(self) -> HVACMode | None:
        """Return current HVAC mode."""
        if not self.coordinator.data:
            return HVACMode.OFF
        return self._heatit_operatingmode_to_hvac_mode(
            self._parameters().get("operatingMode")
        )

    @property
    def hvac_action(self) -> HVACAction | None:
        """Return current HVAC action."""
        data = self.coordinator.data
        if not data:
            return HVACAction.OFF
        return self._heatit_state_to_hvac_action(data.get("state"))

    @property
    def preset_mode(self) -> str:
        """Return the current preset mode (eco or none)."""
        if self._parameters().get("operatingMode") == OPERATING_MODE_ECO:
            return PRESET_ECO
        return PRESET_NONE

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set a new target temperature, and the HVAC mode if one is given."""
        hvac_mode: HVACMode | None = kwargs.get(ATTR_HVAC_MODE)
        if hvac_mode is not None and hvac_mode != self.hvac_mode:
            await self.async_set_hvac_mode(hvac_mode)

        # While off, change the setpoint that heating will start with.
        parameter = SETPOINT_BY_OPERATING_MODE.get(
            self._parameters().get("operatingMode"), "heatingSetpoint"
        )
        await self.coordinator.async_set_parameter(
            parameter, kwargs[ATTR_TEMPERATURE]
        )

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """Switch between eco and normal heating modes."""
        await self.coordinator.async_set_parameter(
            "operatingMode",
            OPERATING_MODE_ECO if preset_mode == PRESET_ECO else OPERATING_MODE_HEAT,
        )

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Set the device's HVAC mode."""
        await self.coordinator.async_set_parameter(
            "operatingMode", OPERATING_MODE_BY_HVAC_MODE[hvac_mode]
        )

    @staticmethod
    def _heatit_operatingmode_to_hvac_mode(operating_mode: int | None) -> HVACMode | None:
        # 0 = Off, 1 = Heat, 2 = Cool, 3 = Eco (Heat with Eco setpoint)
        if operating_mode == OPERATING_MODE_OFF:
            return HVACMode.OFF
        if operating_mode in (OPERATING_MODE_HEAT, OPERATING_MODE_ECO):
            return HVACMode.HEAT
        if operating_mode == OPERATING_MODE_COOL:
            return HVACMode.COOL
        _LOGGER.error("Unknown operating mode from Heatit: %s", operating_mode)
        return None

    def _heatit_state_to_hvac_action(self, state: str | None) -> HVACAction | None:
        if state == "Idle":
            return HVACAction.OFF if self.hvac_mode == HVACMode.OFF else HVACAction.IDLE
        if state == "Heating":
            return HVACAction.HEATING
        if state == "Cooling":
            return HVACAction.COOLING
        _LOGGER.error("Unknown state from Heatit: %s", state)
        return None
