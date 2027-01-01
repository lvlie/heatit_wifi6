"""Tests for the HTTP client."""

import aiohttp
import pytest

from custom_components.heatit_wifi6.api import (
    HeatitConnectionError,
    HeatitResponseError,
    HeatitWiFi6API,
)


@pytest.fixture
async def api(thermostat):
    async with aiohttp.ClientSession() as session:
        yield HeatitWiFi6API(thermostat.url + "/", session)


async def test_get_status(api, thermostat):
    assert await api.get_status() == thermostat.status


async def test_connection_error(api, thermostat):
    thermostat.drop_connections = 1
    assert (await api.get_status())["id"]
    thermostat.drop_connections = 100
    with pytest.raises(HeatitConnectionError):
        await api.get_status()


@pytest.mark.parametrize("body", ["", "oops", "[]", "{}"])
async def test_unusable_status(api, thermostat, body):
    thermostat.raw_body = body
    with pytest.raises(HeatitResponseError):
        await api.get_status()


async def test_invalid_address(thermostat):
    async with aiohttp.ClientSession() as session:
        with pytest.raises(HeatitConnectionError):
            await HeatitWiFi6API("http://", session).get_status()


async def test_set_parameter(api, thermostat):
    await api.set_parameter("heatingSetpoint", 21.5)
    assert thermostat.writes == [{"heatingSetpoint": 21.5}]


async def test_set_parameter_rejected(api, thermostat):
    thermostat.write_response = {"status": "Failed"}
    with pytest.raises(HeatitResponseError):
        await api.set_parameter("heatingSetpoint", 21.5)
    assert len(thermostat.writes) == 1


async def test_http_error(api, thermostat):
    thermostat.http_status = 500
    with pytest.raises(HeatitResponseError):
        await api.set_parameter("heatingSetpoint", 21.5)


async def test_reset_device(api, thermostat):
    thermostat.write_response = {"status": "success"}
    await api.reset_device("kwh")
    assert thermostat.writes == [{"DELETE": "/api/reset/kwh"}]
    with pytest.raises(ValueError, match="everything"):
        await api.reset_device("everything")
