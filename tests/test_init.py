"""Tests for setup, sensors and diagnostics."""

import json

from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import entity_registry as er
from homeassistant.loader import async_get_integration
import pytest

from custom_components.heatit_wifi6.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.heatit_wifi6.sensor import _wifi_signal

from .conftest import CLIMATE, DEVICE_ID, DOMAIN, setup_entry


async def test_setup_and_unload(hass, thermostat, entry):
    assert entry.state is ConfigEntryState.LOADED
    assert thermostat.status_requests == 1
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_setup_retries_when_unreachable(hass, thermostat):
    thermostat.drop_connections = 100
    entry = await setup_entry(hass, thermostat.url)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_unavailable_and_back(hass, thermostat, entry):
    thermostat.http_status = 500
    await entry.runtime_data.async_refresh()
    assert hass.states.get(CLIMATE).state == "unavailable"
    thermostat.http_status = 200
    await entry.runtime_data.async_refresh()
    assert hass.states.get(CLIMATE).state == "heat"


async def test_unique_ids_are_unchanged(hass, thermostat, entry):
    """These must stay the same, or users lose their entities and history."""
    ids = {
        e.unique_id
        for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    }
    prefix = f"heatit_wifi6_{DEVICE_ID}"
    assert {
        prefix,
        f"{prefix}_power",
        f"{prefix}_energy",
        f"{prefix}_wifi_signal_strength",
        f"{prefix}_open_window_detected",
    } <= ids
    assert len(ids) == 14


@pytest.mark.parametrize(
    ("raw", "expected"), [("-63dBm", -63), ("-7 dBm", -7), (None, None), ("", None)]
)
def test_wifi_signal(raw, expected):
    assert _wifi_signal({"network": {"wifiSignalStrength": raw}}) == expected


async def test_diagnostics_hide_private_data(hass, thermostat, entry):
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert result["status"]["parameters"]["heatingSetpoint"] == 24.0
    text = json.dumps(result)
    for private in (DEVICE_ID, "secret-ssid", "02:00:00", "127.0.0.1", "Bathroom"):
        assert private not in text


async def test_brand_images_are_found(hass):
    assert (await async_get_integration(hass, DOMAIN)).has_branding
