"""Data update coordinator for the Heatit WiFi6 integration."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any, TypeAlias

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import HeatitError, HeatitWiFi6API
from .const import DOMAIN, POLL_INTERVAL

_LOGGER = logging.getLogger(__name__)

# The thermostat keeps reporting the old value for a while after it confirmed a
# change (about 20 seconds was seen on firmware 2.26). Written values are
# therefore trusted over reported ones for this many seconds.
SETTLE_TIME = 30
# First refresh after a write, to pick up side effects such as the relay state.
REFRESH_DELAY = 5

HeatitWiFi6ConfigEntry: TypeAlias = "ConfigEntry[HeatitWiFi6Coordinator]"


class HeatitWiFi6Coordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Poll one thermostat and send changes to it."""

    config_entry: HeatitWiFi6ConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: HeatitWiFi6ConfigEntry, api: HeatitWiFi6API
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(minutes=POLL_INTERVAL),
        )
        self._api = api
        # Parameter name -> (written value, loop time until which it is trusted)
        self._written: dict[str, tuple[Any, float]] = {}
        self._cancel_refreshes: list[CALLBACK_TYPE] = []

    @property
    def device_id(self) -> str:
        """Return the ID of the thermostat."""
        return self.data["id"]

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch the status from the thermostat."""
        try:
            data = await self._api.get_status()
        except HeatitError as err:
            raise UpdateFailed(f"Error communicating with thermostat: {err}") from err
        return self._apply_written(data)

    def _apply_written(self, data: dict[str, Any]) -> dict[str, Any]:
        """Return the data with recently written parameters filled in."""
        now = self.hass.loop.time()
        self._written = {
            name: item for name, item in self._written.items() if item[1] > now
        }
        written = {name: value for name, (value, _) in self._written.items()}
        return {**data, "parameters": {**(data.get("parameters") or {}), **written}}

    async def async_set_parameter(self, name: str, value: Any) -> None:
        """Change a parameter on the thermostat and show it right away."""
        try:
            await self._api.set_parameter(name, value)
        except HeatitError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="command_failed",
                translation_placeholders={"error": str(err)},
            ) from err

        self._written[name] = (value, self.hass.loop.time() + SETTLE_TIME)
        self.async_set_updated_data(self._apply_written(self.data))

        self._async_cancel_refreshes()
        self._cancel_refreshes = [
            async_call_later(self.hass, delay, self._async_delayed_refresh)
            for delay in (REFRESH_DELAY, SETTLE_TIME + 1)
        ]

    async def _async_delayed_refresh(self, _now: datetime) -> None:
        """Refresh some time after a write."""
        await self.async_request_refresh()

    @callback
    def _async_cancel_refreshes(self) -> None:
        """Cancel refreshes that are still scheduled."""
        for cancel in self._cancel_refreshes:
            cancel()
        self._cancel_refreshes = []

    async def async_shutdown(self) -> None:
        """Stop polling and cancel scheduled refreshes."""
        self._async_cancel_refreshes()
        await super().async_shutdown()
