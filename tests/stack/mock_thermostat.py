"""Serve the part of the thermostat's HTTP API that the integration uses.

The OpenAPI document in custom_components/heatit_wifi6/docs declares the
parameters of POST /api/parameters as query parameters, but the thermostat
takes them as a JSON body. A mock generated from that document rejects every
command, so this one is written by hand.

Usage:
    python mock_thermostat.py --port 4010
"""

from __future__ import annotations

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from typing import Any

STATUS: dict[str, Any] = {
    "id": "mocked-thermostat",
    "name": "Thermostat_000001",
    "room": "Hall",
    "state": "Idle",
    "currentPower": 0,
    "totalConsumption": 624.24,
    "internalTemperature": 20.2,
    "floorTemperature": 21.2,
    "externalTemperature": 22.2,
    "parameters": {
        "operatingMode": 0,
        "sensorMode": 1,
        "heatingSetpoint": 21.5,
        "coolingSetpoint": 18.5,
        "ecoSetpoint": 18.5,
        "internalMinimumTemperatureLimit": 5.5,
        "internalMaximumTemperatureLimit": 39.5,
        "floorMinimumTemperatureLimit": 5.5,
        "floorMaximumTemperatureLimit": 39.5,
        "externalMinimumTemperatureLimit": 5.5,
        "externalMaximumTemperatureLimit": 39.5,
        "OWD": {"openWindowDetection": False, "activeNow": False},
    },
    "network": {
        "SSID": "Home WiFi",
        "mac": "02:00:00:00:00:01",
        "ipAddress": "192.168.1.10",
        "wifiSignalStrength": "-65dBm",
    },
    "firmware": "2.26",
}


class Handler(BaseHTTPRequestHandler):
    """Answer status requests and store written parameters."""

    def _reply(self, status: int, body: dict[str, Any]) -> None:
        payload = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self) -> None:
        """Return the status."""
        if self.path != "/api/status":
            self._reply(404, {"status": "Failed"})
            return
        self._reply(200, STATUS)

    def do_POST(self) -> None:
        """Change parameters, refusing ones the thermostat does not have."""
        length = int(self.headers.get("Content-Length", 0))
        try:
            data = json.loads(self.rfile.read(length))
        except json.JSONDecodeError:
            data = None
        parameters = STATUS["parameters"]
        if (
            self.path != "/api/parameters"
            or not isinstance(data, dict)
            or not data
            or not data.keys() <= parameters.keys()
        ):
            self._reply(400, {"status": "Failed"})
            return
        parameters.update(data)
        self._reply(200, {"status": "Success"})


def main() -> None:
    """Serve until the process is stopped."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=4010)
    args = parser.parse_args()
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
