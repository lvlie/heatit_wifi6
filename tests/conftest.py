"""Fixtures: a real Home Assistant core and a fake thermostat it talks to."""
from __future__ import annotations

import copy
from pathlib import Path
from types import MappingProxyType
from typing import Any

import pytest
from aiohttp import web
from homeassistant import bootstrap, config_entries, loader
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from custom_components.heatit_wifi6 import api as heatit_api
from custom_components.heatit_wifi6 import coordinator as heatit_coordinator

DOMAIN = "heatit_wifi6"
DEVICE_ID = "device-1"
CLIMATE = "climate.bathroom"

STATUS: dict[str, Any] = {
    "id": DEVICE_ID,
    "room": "Bathroom",
    "name": "Thermostat_000001",
    "state": "Idle",
    "currentPower": 0,
    "totalConsumption": 20.59,
    "internalTemperature": 20.7,
    "floorTemperature": 23.0,
    "externalTemperature": 5.0,
    "parameters": {
        "operatingMode": 1,
        "sensorMode": 0,
        "ecoSetpoint": 18.0,
        "heatingSetpoint": 24.0,
        "coolingSetpoint": 18.0,
        "internalMinimumTemperatureLimit": 5.0,
        "internalMaximumTemperatureLimit": 40.0,
        "floorMinimumTemperatureLimit": 5.0,
        "floorMaximumTemperatureLimit": 28.0,
        "externalMinimumTemperatureLimit": 5.0,
        "externalMaximumTemperatureLimit": 35.0,
        "OWD": {"openWindowDetection": True, "activeNow": False},
    },
    "network": {
        "SSID": "secret-ssid",
        "mac": "02:00:00:00:00:01",
        "ipAddress": "127.0.0.1",
        "wifiSignalStrength": "-63dBm",
    },
    "firmware": "2.26",
}


class FakeThermostat:
    """The thermostat's HTTP API, including its habit of reporting late."""

    def __init__(self) -> None:
        self.status = copy.deepcopy(STATUS)
        self.writes: list[dict[str, Any]] = []
        self.status_requests = 0
        # While set, /api/status keeps returning this instead of the real status.
        self.stale_status: dict[str, Any] | None = None
        self.write_response: dict[str, Any] = {"status": "Success"}
        self.http_status = 200
        self.raw_body: str | None = None
        self.drop_connections = 0
        self.url = ""

    @property
    def parameters(self) -> dict[str, Any]:
        return self.status["parameters"]

    def report_late(self) -> None:
        """Keep reporting the current status, whatever is written next."""
        self.stale_status = copy.deepcopy(self.status)

    async def handle(self, request: web.Request) -> web.Response:
        if self.drop_connections:
            self.drop_connections -= 1
            request.transport.close()
            return web.Response()
        if request.path == "/api/status":
            self.status_requests += 1
            body = self.stale_status or self.status
        else:
            data = await request.json() if request.can_read_body else {}
            self.writes.append(data or {request.method: request.path})
            body = self.write_response
            if self.http_status == 200 and body.get("status") == "Success":
                self.parameters.update(data)
        if self.raw_body is not None:
            return web.Response(text=self.raw_body, status=self.http_status)
        return web.json_response(body, status=self.http_status)


@pytest.fixture
async def thermostat():
    """Run a fake thermostat on a local port."""
    device = FakeThermostat()
    app = web.Application()
    app.router.add_route("*", "/{path:.*}", device.handle)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    device.url = f"http://127.0.0.1:{runner.addresses[0][1]}"
    yield device
    await runner.cleanup()


@pytest.fixture(autouse=True)
def short_delays(monkeypatch):
    """Do not wait for real between retries and after writes."""
    monkeypatch.setattr(heatit_api, "RETRY_DELAY", 0)
    monkeypatch.setattr(heatit_coordinator, "REFRESH_DELAY", 0.05)
    monkeypatch.setattr(heatit_coordinator, "SETTLE_TIME", 0.5)


@pytest.fixture
async def hass(tmp_path):
    """Start a minimal Home Assistant that can load this integration."""
    root = Path(__file__).parent.parent
    (tmp_path / "custom_components").symlink_to(root / "custom_components")
    hass = HomeAssistant(str(tmp_path))
    hass.config.skip_pip = True
    loader.async_setup(hass)
    hass.config_entries = config_entries.ConfigEntries(hass, {})
    await bootstrap.async_load_base_functionality(hass)
    assert await async_setup_component(hass, "homeassistant", {})
    yield hass
    await hass.async_stop(force=True)


@pytest.fixture
async def entry(hass, thermostat):
    """Set up the integration for the fake thermostat."""
    return await setup_entry(hass, thermostat.url)


async def setup_entry(
    hass: HomeAssistant, host: str
) -> config_entries.ConfigEntry:
    """Add and set up a config entry."""
    entry = config_entries.ConfigEntry(
        version=1,
        minor_version=1,
        domain=DOMAIN,
        title="Heatit WiFi6 (Bathroom)",
        data={"name": "Bathroom", "host": host},
        source=config_entries.SOURCE_USER,
        unique_id=DEVICE_ID,
        options={},
        discovery_keys=MappingProxyType({}),
        subentries_data=None,
    )
    await hass.config_entries.async_add(entry)
    await hass.async_block_till_done()
    return entry
