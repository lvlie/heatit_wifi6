# Changelog

All notable changes to this project will be documented in this file.

## [1.5.0] - 2026-12-22

- Fixed: changing the temperature shortly after switching to or from Eco could overwrite the wrong setpoint, because the thermostat reports its old mode for a while.
- Fixed: setting a temperature while the thermostat is off was ignored, also with `hvac_mode` in the same action. While off, the climate entity now shows the heating setpoint.
- Fixed: temperatures above the thermostat's own limit were lowered without notice. The climate entity now uses the limits set on the thermostat.
- Fixed: failed commands were only logged. They now raise an error, after at most about 22 seconds instead of about 90.
- **Changed:** the WiFi signal strength sensor is now a number in dBm (`-63`) instead of text (`-63dBm`). Update templates that use it.
- Added: reconfigure flow, automatic update of a changed IP address, and diagnostics.
- Logo files moved to `brand/`, where Home Assistant looks for them.

## [1.4.1] - 2026-12-21

- Device info is built in a single `DeviceInfo(...)` call. Home Assistant 2026.12 turned `DeviceInfo` into a dataclass and deprecated setting its keys afterwards (`info["connections"] = ...`), which logged two warnings at every startup and stops working in 2027.12.

## [1.4.0] - 2026-11-13

- Requires Home Assistant 2026.11 or newer.
- Climate entity uses the `native_temperature_unit`, `native_current_temperature` and `native_target_temperature` properties. Home Assistant 2026.11 deprecated the old names (they stop working in 2027.11) and logged a warning for this integration at every startup.

## [1.3.1] - 2026-05-08

- Documentation: corrected the OpenAPI spec for `POST /api/parameters` to declare a JSON `requestBody` instead of `in: query` parameters, matching the actual device behaviour. This unblocks the Prism-backed integration test in CI.

## [1.3.0] - 2026-05-08

- **Breaking:** The `extra_state_attributes` blob on the climate entity has been removed. Telemetry and parameters are now exposed as dedicated sensor / binary_sensor entities (some are disabled by default — enable them in the entity registry as needed). Update any automations or templates that referenced `state_attr('climate.<id>', 'param_...')` or `info_...` attributes to use the new entities instead.
- Added internal / external / floor temperature sensors, heating / cooling / eco setpoint diagnostic sensors, and a WiFi signal strength diagnostic sensor.
- Added open-window-detected and open-window-detection-enabled binary sensors.
- Aligned the integration with Home Assistant's developer guidelines: `entry.runtime_data`, shared entity base class, `quality_scale: bronze`, `configuration_url` and MAC connection on the device, translation-keyed entity names.

## [1.2.2] - 2026-03-24

- Fixed climate entity and temperature missing due to async property getter.

## [1.2.1] - 2026-03-24

- Fixed dual climate entity popping up

## [1.2.0] - 2026-03-23

- Fixed climate entity grouping with sensors under a single device.

## [1.1.2] - 2026-03-23

- Prepared for official PR.
- Synchronized domain and logic for better compatibility.

## [1.1.1]

- Enhanced stability and logic improvements.

## [0.9.4]

- Current temperature is now dynamically based on the **sensorMode** configured on the device (Floor, Internal, or External).

## [0.9.3]

- Initial Release
