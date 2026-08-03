"""
mqtt_handler.py
---------------
Thin wrapper around paho-mqtt. Responsible only for connecting, subscribing,
publishing, and reporting connection status — no face-recognition or CSV
logic lives here.

Wire format for JSON topics (attendance/student, attendance/stats) is plain
JSON so Node-RED's "json" node can parse it with zero extra config.
"""

import json
import threading

try:
    import paho.mqtt.client as mqtt
    PAHO_AVAILABLE = True
except ImportError:
    PAHO_AVAILABLE = False

import config


class MQTTHandler:
    def __init__(self, on_control_callback=None, on_status_change=None):
        """
        on_control_callback(command: str): called when Node-RED publishes to attendance/control
        on_status_change(connected: bool): called whenever connection state changes
        """
        self.on_control_callback = on_control_callback
        self.on_status_change = on_status_change
        self.connected = False
        self.client = None
        self._lock = threading.Lock()

        if not PAHO_AVAILABLE:
            print("[mqtt_handler] paho-mqtt is not installed. Run: pip install paho-mqtt")
            return

        self.client = mqtt.Client(client_id=config.MQTT_CLIENT_ID, clean_session=True)
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message

    def connect(self):
        """Non-blocking connect with automatic retry loop running in the
        background (via loop_start). Never raises — connection failures are
        just reported through on_status_change(False)."""
        if self.client is None:
            return
        try:
            self.client.connect_async(config.MQTT_BROKER_HOST, config.MQTT_BROKER_PORT, config.MQTT_KEEPALIVE)
            self.client.loop_start()
        except Exception as e:
            print(f"[mqtt_handler] Could not connect to broker: {e}")
            self._set_connected(False)

    def disconnect(self):
        if self.client is not None:
            self.client.loop_stop()
            self.client.disconnect()

    def _on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            print("[mqtt_handler] Connected to MQTT broker.")
            self._set_connected(True)
            client.subscribe(config.TOPIC_CONTROL)
        else:
            print(f"[mqtt_handler] Connection failed with code {rc}.")
            self._set_connected(False)

    def _on_disconnect(self, client, userdata, rc):
        print("[mqtt_handler] Disconnected from MQTT broker.")
        self._set_connected(False)

    def _on_message(self, client, userdata, msg):
        try:
            payload = msg.payload.decode("utf-8", errors="ignore").strip()
        except Exception:
            payload = ""

        if msg.topic == config.TOPIC_CONTROL:
            if self.on_control_callback:
                self.on_control_callback(payload)

    def _set_connected(self, value):
        with self._lock:
            self.connected = value
        if self.on_status_change:
            self.on_status_change(value)

    # -- Publishers -----------------------------------------------------

    def publish_status(self, message: str):
        self._publish(config.TOPIC_STATUS, message)

    def publish_unknown(self):
        self._publish(config.TOPIC_UNKNOWN, "Unknown Person")

    def publish_student(self, result: dict):
        """result is the dict returned by attendance.process_recognition()."""
        self._publish(config.TOPIC_STUDENT, json.dumps(result))

    def publish_stats(self, stats: dict):
        self._publish(config.TOPIC_STATS, json.dumps(stats))

    def _publish(self, topic, payload):
        if self.client is None or not self.connected:
            return
        try:
            self.client.publish(topic, payload)
        except Exception as e:
            print(f"[mqtt_handler] Publish to {topic} failed: {e}")
