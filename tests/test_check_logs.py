"""Tests for the integration job's log checker."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys

import pytest

SCRIPT = Path(__file__).parent / "stack" / "check_logs.py"
spec = importlib.util.spec_from_file_location("check_logs", SCRIPT)
check_logs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_logs)

# Copied verbatim from a run against Home Assistant 2026.12.4.
PASSING_LOG = """\
2027-01-01 20:10:04.252+00:00 INFO (MainThread) [homeassistant.setup] Setup of domain heatit_wifi6 took 0.00 seconds
2027-01-01 20:10:04.257+00:00 DEBUG (MainThread) [custom_components.heatit_wifi6.coordinator] Finished fetching heatit_wifi6 data in 0.003 seconds (success: True)
2027-01-01 20:10:04.677+00:00 INFO (MainThread) [homeassistant.helpers.entity_registry] Registered new climate.heatit_wifi6 entity: climate.mocked_thermostat
2027-01-01 20:10:14.739+00:00 DEBUG (MainThread) [custom_components.heatit_wifi6.api] set_parameter(operatingMode, 1)
2027-01-01 20:10:14.742+00:00 DEBUG (MainThread) [custom_components.heatit_wifi6.api] POST http://127.0.0.1:4010/api/parameters response (200): {"status": "Success"}
"""

COMMAND_REJECTED = """\
2027-01-01 20:08:07.164+00:00 ERROR (MainThread) [homeassistant.components.automation.set_the_hvac_mode_after_startup] Error while executing automation automation.set_the_hvac_mode_after_startup: The thermostat did not carry out the command: POST http://127.0.0.1:4010/api/parameters returned HTTP 415
"""


@pytest.fixture
def run(tmp_path, monkeypatch):
    """Run the checker on a log, without waiting."""

    def _run(contents: str | None) -> int:
        log = tmp_path / "home-assistant.log"
        if contents is not None:
            log.write_text(contents, encoding="utf-8")
        monkeypatch.setattr(sys, "argv", ["check_logs.py", str(log), "--wait", "0"])
        return check_logs.main()

    return _run


def test_passing_log_is_accepted(run):
    assert run(PASSING_LOG) == 0


@pytest.mark.parametrize("marker", list(check_logs.REQUIRED_MARKERS))
def test_each_marker_is_required(run, marker):
    pattern = check_logs.REQUIRED_MARKERS[marker]
    lines = PASSING_LOG.splitlines(keepends=True)
    assert run("".join(line for line in lines if not pattern.search(line))) == 1


def test_rejected_command_fails(run):
    assert run(PASSING_LOG + COMMAND_REJECTED) == 1


def test_missing_log_fails(run):
    assert run(None) == 1
