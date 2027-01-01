"""Wait for the Heatit WiFi6 integration to work, then scan the log for errors.

Used by the integration job: Home Assistant runs in its official container
with this integration staged into the config directory, and this script
asserts on ``home-assistant.log`` that the integration was set up, that it
fetched the thermostat's status and that a climate action reached the
thermostat.

Usage:
    python check_logs.py ha_config/home-assistant.log [--wait 240]
"""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys
import time

# Lines we consider fatal. Treat anything at ERROR/CRITICAL referencing
# heatit_wifi6 (or that comes from a generic HA component while heatit_wifi6 is
# the only loaded custom integration) as a failure.
ERROR_PATTERNS = [
    re.compile(r"\bERROR\b.*heatit_wifi6", re.IGNORECASE),
    re.compile(r"\bCRITICAL\b.*heatit_wifi6", re.IGNORECASE),
    re.compile(r"Error setting up entry .* for heatit_wifi6", re.IGNORECASE),
    re.compile(r"Unexpected exception.*heatit_wifi6", re.IGNORECASE),
    # The staged automation's command failed or was rejected.
    re.compile(r"\bERROR\b.*automation\.set_the_hvac_mode_after_startup"),
    # The coordinator logs this when a refresh fails.
    re.compile(r"Finished fetching heatit_wifi6 data.*success: False", re.IGNORECASE),
]

# Evidence that the integration did its job, from setup through to a command
# the thermostat accepted. Every entry must be seen.
REQUIRED_MARKERS: dict[str, re.Pattern[str]] = {
    "integration set up": re.compile(r"Setup of domain heatit_wifi6 took"),
    "climate entity registered": re.compile(
        r"Registered new climate\.heatit_wifi6 entity"
    ),
    "status fetched": re.compile(r"Finished fetching heatit_wifi6 data.*success: True"),
    # Sent by the automation that setup_ha_config.py stages.
    "HVAC mode command sent": re.compile(r"set_parameter\(operatingMode, 1\)"),
    "HVAC mode command accepted": re.compile(
        r"POST \S+/api/parameters response \(200\)"
    ),
}


def _read(path: Path) -> str:
    """Return the log contents, or an empty string if it does not exist yet."""
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return ""


def _missing(log: str) -> list[str]:
    """Return the names of the markers that have not been logged yet."""
    return [
        name for name, pattern in REQUIRED_MARKERS.items() if not pattern.search(log)
    ]


TRACEBACK = re.compile(r"Traceback \(most recent call last\)")
# A traceback only counts when its frames or message involve this
# integration. Core components in the CI container raise unrelated ones,
# e.g. bluetooth without NET_ADMIN/NET_RAW.
OURS = re.compile(r"heatit_wifi6", re.IGNORECASE)


def _collect_errors(log: str) -> list[str]:
    """Return the offending lines, including the body of any traceback."""
    errors: list[str] = []
    traceback: list[str] = []

    def flush() -> None:
        if any(OURS.search(line) for line in traceback):
            errors.extend(traceback)
        traceback.clear()

    for line in log.splitlines():
        if traceback:
            traceback.append(line)
            # The exception line is the first unindented one after the frames.
            if line and not line.startswith((" ", "\t")):
                flush()
            continue
        if TRACEBACK.search(line):
            traceback.append(line)
        elif any(pattern.search(line) for pattern in ERROR_PATTERNS):
            errors.append(line)
    flush()
    return errors


def _wait_for_markers(path: Path, timeout: int) -> str:
    """Poll the log until the run resolves, either way, or the timeout passes.

    A logged error is final — there is nothing to wait for once setup or a
    refresh has failed — so a real failure reports in seconds instead of
    burning the whole timeout.
    """
    deadline = time.monotonic() + timeout
    log = _read(path)
    while _missing(log) and not _collect_errors(log) and time.monotonic() < deadline:
        time.sleep(2)
        log = _read(path)
    return log


def main() -> int:
    """Return 0 when the integration loaded and fetched data without errors."""
    parser = argparse.ArgumentParser()
    parser.add_argument("log", type=Path)
    parser.add_argument(
        "--wait",
        type=int,
        default=240,
        help="seconds to wait for the integration to finish loading",
    )
    args = parser.parse_args()

    log = _wait_for_markers(args.log, args.wait)

    errors = _collect_errors(log)
    if errors:
        print("::error::Found errors in the Home Assistant log:")
        for line in errors:
            print(line)
        return 1

    missing = _missing(log)
    if missing:
        print(
            f"::error::Timed out after {args.wait}s waiting for: {', '.join(missing)}.",
            file=sys.stderr,
        )
        if not log:
            print(f"{args.log} was never written.", file=sys.stderr)
        else:
            print("----- last 100 log lines -----", file=sys.stderr)
            print("\n".join(log.splitlines()[-100:]), file=sys.stderr)
        return 1

    print(
        "Home Assistant loaded the heatit_wifi6 integration, fetched the status "
        "and changed the HVAC mode without errors."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
