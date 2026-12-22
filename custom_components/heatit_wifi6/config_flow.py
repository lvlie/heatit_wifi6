"""Config flow for the Heatit WiFi6 integration."""
from __future__ import annotations

import logging
from ipaddress import ip_address
from typing import Any

import voluptuous as vol
from yarl import URL

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_NAME
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo

from .api import HeatitError, HeatitWiFi6API
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_NAME): cv.string,
        vol.Required(CONF_HOST): cv.string,
    }
)
STEP_RECONFIGURE_DATA_SCHEMA = vol.Schema({vol.Required(CONF_HOST): cv.string})


def _normalize_host(host: str) -> str:
    """Return the base URL for what the user typed. Raises ValueError."""
    host = host.strip()
    if "://" not in host:
        host = f"http://{host}"
    return str(URL(host).origin())


def _is_ip_address(base_url: str) -> bool:
    """Return True if the base URL points to an IP address, not a name."""
    try:
        ip_address(URL(base_url).host or "")
    except ValueError:
        return False
    return True


class HeatitWiFi6ConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the config flow for Heatit WiFi6 thermostats."""

    VERSION = 1

    async def _async_get_device_id(self, host: str) -> str:
        """Return the ID of the thermostat at this address."""
        api = HeatitWiFi6API(host, async_get_clientsession(self.hass))
        return (await api.get_status())["id"]

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial setup step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            try:
                host = _normalize_host(user_input[CONF_HOST])
                device_id = await self._async_get_device_id(host)
            except (HeatitError, ValueError) as err:
                _LOGGER.debug("Cannot connect: %s", err)
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(device_id)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"Heatit WiFi6 ({user_input[CONF_NAME]})",
                    data={**user_input, CONF_HOST: host},
                )

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                STEP_USER_DATA_SCHEMA, user_input
            ),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Let the user change the address of a configured thermostat."""
        errors: dict[str, str] = {}
        entry = self._get_reconfigure_entry()

        if user_input is not None:
            try:
                host = _normalize_host(user_input[CONF_HOST])
                device_id = await self._async_get_device_id(host)
            except (HeatitError, ValueError) as err:
                _LOGGER.debug("Cannot connect: %s", err)
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(device_id)
                self._abort_if_unique_id_mismatch(reason="wrong_device")
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_HOST: host}
                )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                STEP_RECONFIGURE_DATA_SCHEMA, user_input or entry.data
            ),
            errors=errors,
        )

    async def async_step_dhcp(
        self, discovery_info: DhcpServiceInfo
    ) -> ConfigFlowResult:
        """Follow a configured thermostat to its new IP address.

        The manifest only asks for devices that are already registered, so
        this never offers to set up a new thermostat.
        """
        host = f"http://{discovery_info.ip}"
        try:
            device_id = await self._async_get_device_id(host)
        except HeatitError:
            return self.async_abort(reason="cannot_connect")

        entry = await self.async_set_unique_id(device_id)
        if entry is None:
            return self.async_abort(reason="wrong_device")
        # An address set up by host name keeps working: leave it alone.
        updates = {CONF_HOST: host} if _is_ip_address(entry.data[CONF_HOST]) else None
        self._abort_if_unique_id_configured(updates=updates)
        return self.async_abort(reason="already_configured")
