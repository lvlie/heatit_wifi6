# Heatit WiFi6 Integration for Home Assistant

> [!WARNING]
> **This thermostat is not local-only. It needs an internet connection to keep working, even with this integration.**
>
> We blocked a Heatit WiFi6 (firmware 2.26) from the internet and kept only local access for Home Assistant. Its local API kept answering, but every reading froze: floor temperature, power and energy stayed at the same values for almost two weeks. They started updating again soon after internet access was restored. Schedules set in the Heatit app also appear to run from Heatit's cloud and stopped while the thermostat was offline.
>
> If you want a thermostat that works fully locally, without a cloud connection, this one is probably not for you. See [Internet access required](#internet-access-required) below.

This integration provides support for Heatit WiFi6 thermostats in Home Assistant.
The device is also sold under various other names depending on the region, such as "Älytermostaatti Pistesarjat WiFi6" in Finland.

## Disclaimer
This software is a third-party integration and is not affiliated with, maintained, or supported by Heatit (Thermo-Floor AS). Use it at your own risk.

## Supported Devices
* Heatit WiFi6 Thermostat (Firmware v2.20 and newer)

## Installation

### Method 1: HACS (Recommended)
1. Ensure [HACS](https://hacs.xyz/) is installed.
2. Go to **HACS** -> **Integrations**.
3. Click the three dots in the top right corner and select **Custom repositories**.
4. Add the URL to this repository, select **Integration** as the category, and click **Add**.
5. Find "Heatit WiFi6" in the list and click **Install**.
6. Restart Home Assistant.

### Method 2: Manual Installation
1. Download the `heatit_wifi6` folder from `custom_components/` in this repository.
2. Copy the folder into your Home Assistant `config/custom_components/` directory.
3. Restart Home Assistant.

## Setup
1. Ensure your thermostat is connected to your local WiFi network via the official Heatit mobile app.
2. In Home Assistant, go to **Settings** -> **Devices & Services** -> **Add Integration**.
3. Search for **Heatit WiFi6**.
4. Enter a descriptive name for your device.
5. Enter the local IP address of the thermostat (e.g., `http://192.168.1.50`).
6. Submit the configuration.

### Changing the address
If the thermostat gets a new IP address, Home Assistant normally picks it up by itself (through DHCP discovery). To change the address by hand, go to **Settings** -> **Devices & Services** -> **Heatit WiFi6**, open the three dots menu of the thermostat and select **Reconfigure**.

## Removal
1. Go to **Settings** -> **Devices & Services** -> **Heatit WiFi6**.
2. Open the three dots menu of the thermostat and select **Delete**. The thermostat itself keeps its settings.
3. To remove the integration as well, delete it in HACS, or delete the `custom_components/heatit_wifi6` folder if you installed it manually. Then restart Home Assistant.

## Internet access required
Although Home Assistant talks to the thermostat over your local network (`local_polling`), the thermostat itself depends on Heatit's cloud:

* **Readings freeze without internet.** On a thermostat blocked from the internet by a firewall, `/api/status` kept responding, but the temperature, power and energy values stayed frozen until internet access was restored. Home Assistant then shows stale values that look valid.
* **App schedules run from the cloud.** Schedules set in the Heatit app are not visible in or settable through the local API, and they stopped running while the thermostat was offline.
* **The app needs it too.** The Heatit app reaches the thermostat through the cloud, so it cannot see or configure a thermostat that has no internet access.

If you put the thermostat on an isolated IoT network, allow it outbound internet access. If you want schedules that work without the cloud, use Home Assistant automations that set the HVAC mode and target temperature through this integration. Its readings may still freeze without internet access, though.

This was observed on one thermostat running firmware 2.26. Other firmware versions may behave differently.

## Features & Usage
* **Climate entity:** Heat / Cool / Off modes, target temperature, and an Eco preset.
* **Temperature while off:** Setting a temperature while the thermostat is off changes the heating setpoint and leaves it off. Include `hvac_mode` in `climate.set_temperature` to turn it on in the same action.
* **Temperature limits:** With a floor, internal or external sensor, the climate entity uses the matching minimum and maximum limits set on the thermostat. A temperature outside them gives an error.
* **Failed commands:** An action fails with an error if the thermostat cannot be reached or rejects the command.
* **Diagnostics:** Download diagnostics from the device page for bug reports. IDs, names and network details are left out.
* **Sensor modes:** Supports Floor, Internal, and External sensor modes. The climate entity's current temperature automatically reflects the active sensor mode.
* **Sensors (enabled by default):** Current temperature, target temperature, power, and energy.
* **Sensors (disabled by default, enable per-entity if needed):**
    * Internal, external, and floor temperatures (always available, regardless of sensor mode)
    * Heating, cooling, and eco setpoints (diagnostic)
    * WiFi signal strength (diagnostic)
* **Binary sensors:** Open window detected, and open window detection enabled (diagnostic).
* **Device page:** Each thermostat is linked to its web UI via the `Visit` button (uses the device's local IP) and shows the WiFi MAC under connections.
* **Polling:** Local polling once per minute.
* **Advanced control:** Parameters can be changed via HTTP POST to `/api/parameters` on the device. See the OpenAPI documentation in the `docs` folder.
* **Energy meter:** Reset the kWh meter by sending a DELETE request to `/api/reset/kwh` on the device.

## Version History
* **1.5.0**
    * Fixed: changing the temperature shortly after switching to or from Eco could overwrite the wrong setpoint, because the thermostat reports its old mode for a while.
    * Fixed: setting a temperature while the thermostat is off was ignored, also with `hvac_mode` in the same action. While off, the climate entity now shows the heating setpoint.
    * Fixed: temperatures above the thermostat's own limit were lowered without notice. The climate entity now uses the limits set on the thermostat.
    * Fixed: failed commands were only logged. They now raise an error, after at most about 22 seconds instead of about 90.
    * **Changed:** the WiFi signal strength sensor is now a number in dBm (`-63`) instead of text (`-63dBm`). Update templates that use it.
    * Added: reconfigure flow, automatic update of a changed IP address, and diagnostics.
    * Logo files moved to `brand/`, where Home Assistant looks for them.
* **1.4.1**
    * Device info is built in a single `DeviceInfo(...)` call. Home Assistant 2026.12 turned `DeviceInfo` into a dataclass and deprecated setting its keys afterwards (`info["connections"] = ...`), which logged two warnings at every startup and stops working in 2027.12.
* **1.4.0**
    * Requires Home Assistant 2026.11 or newer.
    * Climate entity uses the `native_temperature_unit`, `native_current_temperature` and `native_target_temperature` properties. Home Assistant 2026.11 deprecated the old names (they stop working in 2027.11) and logged a warning for this integration at every startup.
* **1.3.1**
    * Documentation: corrected the OpenAPI spec for `POST /api/parameters` to declare a JSON `requestBody` instead of `in: query` parameters, matching the actual device behaviour. This unblocks the Prism-backed integration test in CI.
* **1.3.0**
    * **Breaking:** The `extra_state_attributes` blob on the climate entity has been removed. Telemetry and parameters are now exposed as dedicated sensor / binary_sensor entities (some are disabled by default — enable them in the entity registry as needed). Update any automations or templates that referenced `state_attr('climate.<id>', 'param_...')` or `info_...` attributes to use the new entities instead.
    * Added internal / external / floor temperature sensors, heating / cooling / eco setpoint diagnostic sensors, and a WiFi signal strength diagnostic sensor.
    * Added open-window-detected and open-window-detection-enabled binary sensors.
    * Aligned the integration with Home Assistant's developer guidelines: `entry.runtime_data`, shared entity base class, `quality_scale: bronze`, `configuration_url` and MAC connection on the device, translation-keyed entity names.
* **1.2.2**
    * Fixed climate entity and temperature missing due to async property getter.
* **1.2.1**
    * Fixed dual climate entity popping up 
* **1.2.0**
    * Fixed climate entity grouping with sensors under a single device.
* **1.1.2**
    * Prepared for official PR.
    * Synchronized domain and logic for better compatibility.
* **1.1.1**
    * Enhanced stability and logic improvements.
* **0.9.4**
    * Current temperature is now dynamically based on the **sensorMode** configured on the device (Floor, Internal, or External).
* **0.9.3**
    * Initial Release

## Credits
This integration was originally written by [mattik-gh](https://github.com/mattik-gh/heatit_wifi6). This repository started as a fork of that work and is now maintained separately. Please report problems with this version in [its own issue tracker](https://github.com/lvlie/heatit_wifi6/issues).

## License
This software is licensed under the [MIT License](LICENSE.md).
