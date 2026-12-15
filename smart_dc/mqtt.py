"""MQTT telemetry consumer. Uses the same validation and incident lifecycle as HTTP."""
import json
import logging
import os
from .config import Config
from .storage import Store


def collect(path, host, port=8883, ca=None, insecure_local=False, cfg=None):
    import paho.mqtt.client as mqtt
    if insecure_local and host not in ("localhost", "127.0.0.1"):
        raise ValueError("Plain MQTT is restricted to an explicit localhost bench")
    store, cfg = Store(path), cfg or Config()
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="smart-dc-collector")
    if os.getenv("SMART_DC_MQTT_USER"):
        client.username_pw_set(os.environ["SMART_DC_MQTT_USER"], os.getenv("SMART_DC_MQTT_PASSWORD"))
    if not insecure_local:
        client.tls_set(ca_certs=ca)
    client.reconnect_delay_set(min_delay=1, max_delay=30)

    def connected(client, userdata, flags, reason_code, properties):
        if reason_code == 0:
            client.subscribe("smartdc/+/telemetry", qos=1)

    def message(client, userdata, msg):
        try:
            if len(msg.payload) > 16384:
                raise ValueError("Telemetry message too large")
            payload = json.loads(msg.payload)
            if msg.topic != f"smartdc/{payload.get('device_id')}/telemetry":
                raise ValueError("Topic and device_id mismatch")
            store.ingest(payload, cfg)
        except (ValueError, TypeError, AttributeError, UnicodeDecodeError) as exc:
            store.reject(str(exc))
            logging.warning("Rejected telemetry (%s)", type(exc).__name__)

    client.on_connect = connected
    client.on_message = message
    client.connect(host, port, keepalive=30)
    try:
        client.loop_forever()
    except KeyboardInterrupt:
        client.disconnect()
