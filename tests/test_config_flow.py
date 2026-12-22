"""Tests for the config flow."""
import pytest
from homeassistant.config_entries import SOURCE_DHCP, SOURCE_RECONFIGURE, SOURCE_USER
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo

from custom_components.heatit_wifi6 import config_flow
from custom_components.heatit_wifi6.config_flow import _normalize_host

from .conftest import DEVICE_ID, DOMAIN


async def start(hass, **user_input):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] == "form"
    return await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input
    )


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        ("192.168.1.5", "http://192.168.1.5"),
        (" http://192.168.1.5/ ", "http://192.168.1.5"),
        ("http://192.168.1.5/api/status", "http://192.168.1.5"),
        ("thermostat.local:8080", "http://thermostat.local:8080"),
    ],
)
def test_normalize_host(typed, expected):
    assert _normalize_host(typed) == expected


async def test_user(hass, thermostat):
    address = thermostat.url.removeprefix("http://") + "/"
    result = await start(hass, name="Bathroom", host=address)
    assert result["type"] == "create_entry"
    assert result["data"] == {"name": "Bathroom", "host": thermostat.url}
    assert result["result"].unique_id == DEVICE_ID


@pytest.mark.parametrize("host", ["http://", "http://[bad"])
async def test_user_invalid_address(hass, thermostat, host):
    result = await start(hass, name="Bathroom", host=host)
    assert result["errors"] == {"base": "cannot_connect"}


async def test_user_cannot_connect_then_recovers(hass, thermostat):
    thermostat.http_status = 500
    result = await start(hass, name="Bathroom", host=thermostat.url)
    assert result["errors"] == {"base": "cannot_connect"}
    thermostat.http_status = 200
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Bathroom", "host": thermostat.url}
    )
    assert result["type"] == "create_entry"


async def test_user_already_configured(hass, thermostat, entry):
    result = await start(hass, name="Again", host=thermostat.url)
    assert result["reason"] == "already_configured"


async def reconfigure(hass, entry, host):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id}
    )
    assert result["step_id"] == "reconfigure"
    return await hass.config_entries.flow.async_configure(
        result["flow_id"], {"host": host}
    )


async def test_reconfigure(hass, thermostat, entry):
    new = thermostat.url.replace("127.0.0.1", "localhost")
    result = await reconfigure(hass, entry, new)
    assert result["reason"] == "reconfigure_successful"
    assert entry.data == {"name": "Bathroom", "host": new}
    await hass.async_block_till_done()


async def test_reconfigure_wrong_device(hass, thermostat, entry):
    thermostat.status["id"] = "another-device"
    result = await reconfigure(hass, entry, thermostat.url)
    assert result["reason"] == "wrong_device"


async def test_reconfigure_cannot_connect(hass, thermostat, entry):
    thermostat.http_status = 500
    result = await reconfigure(hass, entry, thermostat.url)
    assert result["errors"] == {"base": "cannot_connect"}


@pytest.fixture
def found_at_new_ip(monkeypatch):
    """Let the thermostat answer at an address that does not exist here."""
    found = {"id": DEVICE_ID}

    async def get_device_id(self, host):
        return found["id"]

    monkeypatch.setattr(
        config_flow.HeatitWiFi6ConfigFlow, "_async_get_device_id", get_device_id
    )
    return found


async def dhcp(hass):
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_DHCP},
        data=DhcpServiceInfo(
            ip="127.0.0.2", hostname="thermostat", macaddress="020000000001"
        ),
    )
    await hass.async_block_till_done()
    return result["reason"]


async def test_dhcp_follows_new_ip(hass, thermostat, entry, found_at_new_ip):
    assert await dhcp(hass) == "already_configured"
    assert entry.data["host"] == "http://127.0.0.2"


async def test_dhcp_keeps_host_name(hass, thermostat, entry, found_at_new_ip):
    data = {**entry.data, "host": "http://thermostat.local"}
    hass.config_entries.async_update_entry(entry, data=data)
    assert await dhcp(hass) == "already_configured"
    assert entry.data["host"] == "http://thermostat.local"


async def test_dhcp_other_device(hass, thermostat, entry, found_at_new_ip):
    found_at_new_ip["id"] = "another-device"
    assert await dhcp(hass) == "wrong_device"
    assert entry.data["host"] == thermostat.url


async def test_dhcp_no_thermostat(hass, thermostat, entry):
    assert await dhcp(hass) == "cannot_connect"
