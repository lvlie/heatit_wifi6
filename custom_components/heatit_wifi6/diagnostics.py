"""Diagnostics support for the Heatit WiFi6 integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_HOST, CONF_NAME
from homeassistant.core import HomeAssistant

from .coordinator import HeatitWiFi6ConfigEntry

TO_REDACT = {CONF_HOST, CONF_NAME, "id", "room", "SSID", "mac", "ipAddress"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: HeatitWiFi6ConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    coordinator = entry.runtime_data
    return {
        "entry_data": async_redact_data(dict(entry.data), TO_REDACT),
        "last_update_success": coordinator.last_update_success,
        "status": async_redact_data(coordinator.data, TO_REDACT),
    }
