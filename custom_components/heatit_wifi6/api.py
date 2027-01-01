"""HTTP client for the Heatit WiFi6 thermostat REST API."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

import aiohttp

from .const import API_PARAMETERS, API_RESET, API_STATUS

_LOGGER = logging.getLogger(__name__)

RETRY_DELAY = 2


class HeatitError(Exception):
    """Base class for errors raised by the thermostat client."""


class HeatitConnectionError(HeatitError):
    """The thermostat could not be reached."""


class HeatitResponseError(HeatitError):
    """The thermostat answered, but not with what was asked for."""


class HeatitWiFi6API:
    """Thin async wrapper around the thermostat's HTTP API."""

    def __init__(self, host: str, session: aiohttp.ClientSession) -> None:
        """Initialize the client for one thermostat."""
        self._host = host.rstrip("/")
        self._session = session

    async def _request(
        self,
        method: str,
        endpoint: str,
        *,
        json_body: dict[str, Any] | None = None,
        timeout_seconds: float = 5,
        retries: int = 0,
    ) -> dict[str, Any]:
        """Send an HTTP request and return the JSON object in the answer.

        Only connection problems are retried. An answer from the thermostat,
        good or bad, is final.
        """
        url = f"{self._host}{endpoint}"
        client_timeout = aiohttp.ClientTimeout(total=timeout_seconds)

        attempt = 0
        while True:
            try:
                async with self._session.request(
                    method, url, json=json_body, timeout=client_timeout
                ) as response:
                    status = response.status
                    text = await response.text()
                break
            except (TimeoutError, aiohttp.ClientError, ValueError) as err:
                # ValueError covers addresses that aiohttp cannot parse.
                if attempt >= retries or isinstance(err, ValueError):
                    raise HeatitConnectionError(
                        f"{method} {url} failed: {err or type(err).__name__}"
                    ) from err
                attempt += 1
                _LOGGER.debug("%s %s failed, retrying: %r", method, url, err)
                await asyncio.sleep(RETRY_DELAY)

        _LOGGER.debug("%s %s response (%s): %s", method, url, status, text)
        if status >= 400:
            raise HeatitResponseError(f"{method} {url} returned HTTP {status}")
        try:
            data = json.loads(text)
        except json.JSONDecodeError as err:
            raise HeatitResponseError(f"{method} {url} returned invalid JSON") from err
        if not isinstance(data, dict):
            raise HeatitResponseError(f"{method} {url} did not return an object")
        return data

    @staticmethod
    def _check_success(action: str, response: dict[str, Any]) -> None:
        """Raise unless the thermostat confirmed the command."""
        if str(response.get("status")).lower() != "success":
            raise HeatitResponseError(f"{action} was rejected: {response}")

    async def get_status(self) -> dict[str, Any]:
        """Return the full status payload from the thermostat."""
        data = await self._request("GET", API_STATUS, retries=1)
        if not data.get("id"):
            raise HeatitResponseError("Status does not contain a device ID")
        return data

    async def set_parameter(self, parameter: str, value: Any) -> None:
        """Update a single thermostat parameter."""
        _LOGGER.debug("set_parameter(%s, %s)", parameter, value)
        response = await self._request(
            "POST",
            API_PARAMETERS,
            json_body={parameter: value},
            timeout_seconds=10,
            retries=1,
        )
        self._check_success(f"set_parameter({parameter}, {value})", response)

    async def reset_device(self, reset_type: str = "kwh") -> None:
        """Send a reset command to the thermostat."""
        if reset_type not in ("factory", "settings", "kwh"):
            raise ValueError(f"Unknown reset_type: {reset_type}")
        response = await self._request("DELETE", f"{API_RESET}/{reset_type}")
        self._check_success(f"reset_device({reset_type})", response)
