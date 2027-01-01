"""Tests for the climate entity."""

import asyncio

from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
import pytest

from .conftest import CLIMATE


async def call(hass, service, **data):
    await hass.services.async_call(
        "climate", service, {"entity_id": CLIMATE, **data}, blocking=True
    )


def attr(hass, name):
    return hass.states.get(CLIMATE).attributes[name]


async def test_state(hass, thermostat, entry):
    state = hass.states.get(CLIMATE)
    assert state.state == "heat"
    assert state.attributes["current_temperature"] == 23.0
    assert state.attributes["temperature"] == 24.0
    assert state.attributes["hvac_action"] == "idle"
    assert state.attributes["preset_mode"] == "none"


async def test_heating_state(hass, thermostat, entry):
    thermostat.status.update(state="Heating", currentPower=440)
    await entry.runtime_data.async_refresh()
    assert attr(hass, "hvac_action") == "heating"
    assert hass.states.get("sensor.bathroom_power").state == "440"


# Bug 1: eco could overwrite the heating setpoint.


async def test_temperature_after_eco_changes_eco_setpoint(hass, thermostat, entry):
    """The thermostat still reports the old mode right after the change."""
    thermostat.report_late()
    await call(hass, "set_preset_mode", preset_mode="eco")
    assert attr(hass, "preset_mode") == "eco"
    assert attr(hass, "temperature") == 18.0

    await entry.runtime_data.async_refresh()
    assert attr(hass, "preset_mode") == "eco"

    await call(hass, "set_temperature", temperature=18.5)
    assert thermostat.writes == [{"operatingMode": 3}, {"ecoSetpoint": 18.5}]
    assert thermostat.parameters["heatingSetpoint"] == 24.0


async def test_quick_mode_changes_keep_last_one(hass, thermostat, entry):
    thermostat.report_late()
    await call(hass, "set_preset_mode", preset_mode="eco")
    await call(hass, "set_preset_mode", preset_mode="none")
    thermostat.stale_status["parameters"]["operatingMode"] = 3
    await entry.runtime_data.async_refresh()
    assert attr(hass, "preset_mode") == "none"


async def test_device_wins_after_settling(hass, thermostat, entry):
    """A value that the thermostat never took over does not stick."""
    thermostat.report_late()
    await call(hass, "set_preset_mode", preset_mode="eco")
    await asyncio.sleep(0.6)
    await entry.runtime_data.async_refresh()
    assert attr(hass, "preset_mode") == "none"


async def test_write_schedules_refresh(hass, thermostat, entry):
    before = thermostat.status_requests
    await call(hass, "turn_off")
    await asyncio.sleep(0.2)
    await hass.async_block_till_done()
    assert thermostat.status_requests > before


# Bug 2: setting a temperature while off was ignored.


async def test_temperature_while_off(hass, thermostat, entry):
    await call(hass, "turn_off")
    thermostat.writes.clear()
    await call(hass, "set_temperature", temperature=22)
    assert thermostat.writes == [{"heatingSetpoint": 22.0}]
    assert hass.states.get(CLIMATE).state == "off"
    assert attr(hass, "temperature") == 22.0


async def test_temperature_with_hvac_mode_while_off(hass, thermostat, entry):
    await call(hass, "turn_off")
    thermostat.writes.clear()
    await call(hass, "set_temperature", temperature=22, hvac_mode="heat")
    assert thermostat.writes == [{"operatingMode": 1}, {"heatingSetpoint": 22.0}]
    assert hass.states.get(CLIMATE).state == "heat"


async def test_temperature_with_cool_mode(hass, thermostat, entry):
    await call(hass, "set_temperature", temperature=20, hvac_mode="cool")
    assert thermostat.writes == [{"operatingMode": 2}, {"coolingSetpoint": 20.0}]


# Bug 3: setpoints above the thermostat's limit were lowered silently.


async def test_temperature_above_limit_is_refused(hass, thermostat, entry):
    assert attr(hass, "max_temp") == 28.0
    with pytest.raises(ServiceValidationError):
        await call(hass, "set_temperature", temperature=30)
    assert thermostat.writes == []


@pytest.mark.parametrize(
    ("sensor_mode", "max_temp"), [(0, 28), (1, 40), (2, 40), (3, 35), (4, 40), (5, 40)]
)
async def test_limits_follow_sensor_mode(
    hass, thermostat, entry, sensor_mode, max_temp
):
    thermostat.parameters["sensorMode"] = sensor_mode
    thermostat.parameters["internalMaximumTemperatureLimit"] = 40
    await entry.runtime_data.async_refresh()
    assert attr(hass, "max_temp") == max_temp
    assert attr(hass, "min_temp") == 5


# Bug 4: failed commands were only logged.


@pytest.mark.parametrize(
    ("service", "data"),
    [
        ("set_temperature", {"temperature": 22}),
        ("set_preset_mode", {"preset_mode": "eco"}),
        ("set_hvac_mode", {"hvac_mode": "off"}),
        ("turn_off", {}),
    ],
)
async def test_failed_command_raises(hass, thermostat, entry, service, data):
    thermostat.write_response = {"status": "Failed"}
    before = hass.states.get(CLIMATE)
    with pytest.raises(HomeAssistantError) as err:
        await call(hass, service, **data)
    assert err.value.translation_key == "command_failed"
    assert hass.states.get(CLIMATE) == before


async def test_unreachable_command_raises(hass, thermostat, entry):
    thermostat.drop_connections = 100
    with pytest.raises(HomeAssistantError):
        await call(hass, "turn_off")
