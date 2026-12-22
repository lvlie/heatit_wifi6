"""The Heatit WiFi6 integration."""
from __future__ import annotations

from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import HeatitWiFi6API
from .coordinator import HeatitWiFi6ConfigEntry, HeatitWiFi6Coordinator

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.CLIMATE,
    Platform.SENSOR,
]


async def async_setup_entry(
    hass: HomeAssistant, entry: HeatitWiFi6ConfigEntry
) -> bool:
    """Set up Heatit WiFi6 from a config entry."""
    api = HeatitWiFi6API(entry.data[CONF_HOST], async_get_clientsession(hass))
    coordinator = HeatitWiFi6Coordinator(hass, entry, api)
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: HeatitWiFi6ConfigEntry
) -> bool:
    """Unload a Heatit WiFi6 config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
