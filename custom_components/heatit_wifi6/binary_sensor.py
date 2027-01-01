"""Binary sensor platform for the Heatit WiFi6 thermostat."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import CONF_NAME, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import HeatitWiFi6ConfigEntry, HeatitWiFi6Coordinator
from .entity import HeatitWiFi6Entity

# Read-only platform: the coordinator does the polling.
PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class HeatitWiFi6BinarySensorEntityDescription(BinarySensorEntityDescription):
    """Describe a Heatit WiFi6 binary sensor."""

    value_fn: Callable[[dict[str, Any]], bool | None]


def _owd_field(name: str) -> Callable[[dict[str, Any]], bool | None]:
    def _value(data: dict[str, Any]) -> bool | None:
        owd = (data.get("parameters") or {}).get("OWD") or {}
        value = owd.get(name)
        return None if value is None else bool(value)

    return _value


BINARY_SENSOR_DESCRIPTIONS: tuple[HeatitWiFi6BinarySensorEntityDescription, ...] = (
    HeatitWiFi6BinarySensorEntityDescription(
        key="open_window_detected",
        translation_key="open_window_detected",
        device_class=BinarySensorDeviceClass.WINDOW,
        value_fn=_owd_field("activeNow"),
    ),
    HeatitWiFi6BinarySensorEntityDescription(
        key="open_window_detection_enabled",
        translation_key="open_window_detection_enabled",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=_owd_field("openWindowDetection"),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HeatitWiFi6ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Heatit WiFi6 binary sensors from a config entry."""
    name = entry.data[CONF_NAME]
    async_add_entities(
        HeatitWiFi6BinarySensor(entry.runtime_data, name, description)
        for description in BINARY_SENSOR_DESCRIPTIONS
    )


class HeatitWiFi6BinarySensor(HeatitWiFi6Entity, BinarySensorEntity):
    """A Heatit WiFi6 binary sensor backed by a BinarySensorEntityDescription."""

    entity_description: HeatitWiFi6BinarySensorEntityDescription

    def __init__(
        self,
        coordinator: HeatitWiFi6Coordinator,
        device_name: str,
        description: HeatitWiFi6BinarySensorEntityDescription,
    ) -> None:
        """Initialize the binary sensor."""
        super().__init__(coordinator, device_name)
        self.entity_description = description
        self._attr_unique_id = f"heatit_wifi6_{self._device_id}_{description.key}"

    @property
    def is_on(self) -> bool | None:
        """Return the state reported by the thermostat."""
        data = self.coordinator.data
        if not data:
            return None
        return self.entity_description.value_fn(data)
