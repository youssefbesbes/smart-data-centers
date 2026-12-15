# ESP32 bench integration

This reference firmware has not been compiled or flashed in this environment. It is intended for a **low-voltage fan bench**, not direct switching of mains cooling equipment.

## Parts and software

- ESP32 development board, DHT22 with the appropriate pull-up resistor, low-voltage fan, suitable MOSFET/driver and protection components.
- Arduino IDE with Espressif's ESP32 board package, Adafruit DHT sensor library (and its Unified Sensor dependency), and PubSubClient.
- A TLS MQTT broker, a trusted CA certificate, per-device credentials and a synchronised device clock.

## Setup

1. Connect the sensor data pin to GPIO 4 and the fan driver input to GPIO 25. Use a suitable separate fan supply and common ground. Never power a fan directly from a GPIO.
2. Copy `firmware/secrets.example.h` to `firmware/secrets.h`. Enter Wi-Fi, broker credentials, the registered device ID and the broker CA. This file is ignored by git.
3. Generate thresholds with `python tools/export_firmware_config.py config.example.json`. Review `firmware/settings.h`.
4. Open `firmware/smart_dc_esp32.ino`, choose your actual board and compile. Resolve installed-library differences before flashing.
5. Register the device in SMART DC. Start the MQTT collector with the same configuration as the web application.
6. Check serial logs, accepted samples and device freshness. Disconnect the sensor and broker separately, then confirm local fan behaviour and recovery.

The fan turns on at the critical threshold and stays on until the stop threshold is reached. A failed/stale sensor requests cooling locally. Network retries have bounded timeouts but this Arduino loop is not a certified real-time safety controller. An external interlock is needed for safety-critical equipment.

The sketch publishes QoS 0, not guaranteed delivery; the collector subscribes QoS 1 but cannot upgrade a publisher's delivery guarantee. Deduplication protects against duplicate collection where messages have the same ID. Offline buffering and actuator feedback are future work. Fan commands are not proof the fan is physically spinning: add tachometer/current feedback for a pilot.

CPU utilisation is `null` in the sensor payload. Do not substitute random CPU values in physical-device messages. Temperature thresholds in this academic model must be reviewed for the sensor location and equipment before deployment.

## Broker requirements

Use authenticated TLS on port 8883, validate the CA, and allow each device to publish only its own `smartdc/<device_id>/telemetry` topic. Give the collector read-only subscription rights. The insecure collector option is restricted to a local test broker and is not a deployment recommendation.
