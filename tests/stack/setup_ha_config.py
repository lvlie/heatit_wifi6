"""Pre-seed a Home Assistant config directory with this integration loaded.

Writes:
  - configuration.yaml, with an automation that changes the HVAC mode
  - .storage/core.config_entries containing one heatit_wifi6 config entry
  - custom_components/heatit_wifi6/ as a copy of the integration in this repo

Usage:
    python setup_ha_config.py --config-dir ha_config --host http://127.0.0.1:4010
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import sys
import uuid

REPO_ROOT = Path(__file__).resolve().parents[2]
INTEGRATION_SRC = REPO_ROOT / "custom_components" / "heatit_wifi6"

CONFIGURATION_YAML = """\
default_config:

logger:
  default: info
  logs:
    custom_components.heatit_wifi6: debug

automation:
  - alias: Set the HVAC mode after startup
    triggers:
      - trigger: homeassistant
        event: start
    actions:
      - delay: "00:00:10"
      - action: climate.set_hvac_mode
        target:
          entity_id: climate.mocked_thermostat
        data:
          hvac_mode: heat
"""


def write_config_entries(config_dir: Path, host: str) -> None:
    """Store a config entry, in a format that core migrates to its own."""
    storage_dir = config_dir / ".storage"
    storage_dir.mkdir(parents=True, exist_ok=True)
    created = "2024-01-01T00:00:00+00:00"
    payload = {
        "version": 1,
        "minor_version": 1,
        "key": "core.config_entries",
        "data": {
            "entries": [
                {
                    "entry_id": uuid.uuid4().hex,
                    "version": 1,
                    "minor_version": 1,
                    "domain": "heatit_wifi6",
                    "title": "Mocked thermostat",
                    "data": {"host": host, "name": "Mocked thermostat"},
                    "options": {},
                    "pref_disable_new_entities": False,
                    "pref_disable_polling": False,
                    "source": "user",
                    "unique_id": None,
                    "disabled_by": None,
                    "created_at": created,
                    "modified_at": created,
                    "discovery_keys": {},
                }
            ]
        },
    }
    (storage_dir / "core.config_entries").write_text(
        json.dumps(payload, indent=2), encoding="utf-8"
    )


def copy_integration(config_dir: Path) -> None:
    """Copy the integration from this repository into the config directory."""
    dest = config_dir / "custom_components" / "heatit_wifi6"
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(INTEGRATION_SRC, dest)


def main() -> int:
    """Stage the config directory."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--config-dir", type=Path, required=True)
    parser.add_argument("--host", required=True)
    args = parser.parse_args()

    args.config_dir.mkdir(parents=True, exist_ok=True)
    (args.config_dir / "configuration.yaml").write_text(
        CONFIGURATION_YAML, encoding="utf-8"
    )
    copy_integration(args.config_dir)
    write_config_entries(args.config_dir, args.host)

    print(f"Staged Home Assistant config at {args.config_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
