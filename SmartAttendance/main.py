"""
main.py
-------
Entry point. Wires together:

    ESP32-CAM (HTTP snapshot) -> face_recognition_module -> attendance -> csv_manager
                                                                        -> mqtt_handler (publish)
    Node-RED -> mqtt_handler (subscribe) -> control the loop
    Everything is reflected live in gui.py

The ESP32-CAM is the camera: it serves JPEG snapshots over HTTP (see
esp32/esp32_cam_server.ino) and this file just pulls frames from that URL —
there is no separate sensor or webcam involved.

Run with:  python main.py
"""

import threading
import time
import urllib.request
import numpy as np
import tkinter as tk
import cv2

import config
import csv_manager
import face_recognition_module
import attendance
import mqtt_handler
from gui import AttendanceGUI


class AttendanceApp:
    def __init__(self):
        csv_manager.ensure_data_files()

        self.running = True
        self.recognition_active = True  # can be toggled by Node-RED "Start/Stop"
        self.last_seen = {}  # student_id -> last processed timestamp (cooldown)

        self.engine = face_recognition_module.FaceRecognitionEngine()

        self.root = tk.Tk()
        self.gui = AttendanceGUI(self.root, on_close=self.shutdown)

        self.mqtt = mqtt_handler.MQTTHandler(
            on_control_callback=self.handle_control_command,
            on_status_change=self.handle_mqtt_status,
        )
        self.mqtt.connect()

        self.camera_thread = threading.Thread(target=self._camera_loop, daemon=True)
        self.camera_thread.start()

        self.stats_thread = threading.Thread(target=self._stats_loop, daemon=True)
        self.stats_thread.start()

        self.gui.update_stats(attendance.get_stats())
        self.gui.show_banner("System Ready", "info")

    # ------------------------------------------------------------------
    # Camera handling — pulls a JPEG snapshot from the ESP32-CAM over HTTP
    # ------------------------------------------------------------------
    def _fetch_snapshot(self):
        """Grab one JPEG frame from the ESP32-CAM. Returns a BGR OpenCV
        image, or None if the fetch failed for any reason (ESP32 off,
        wrong IP, network hiccup, etc.) — callers just treat None as
        'camera unavailable this cycle' and try again next loop."""
        try:
            resp = urllib.request.urlopen(config.ESP32_CAM_URL, timeout=config.CAM_FETCH_TIMEOUT)
            img_bytes = np.array(bytearray(resp.read()), dtype=np.uint8)
            frame = cv2.imdecode(img_bytes, cv2.IMREAD_COLOR)
            if frame is None:
                raise ValueError("Decoded frame is empty/invalid")
            return frame
        except Exception as e:
            print(f"[main] Could not fetch snapshot from ESP32-CAM: {e}")
            return None

    def _camera_loop(self):
        while self.running:
            frame = self._fetch_snapshot()

            if frame is None:
                self.root.after(0, lambda: self.gui.set_connection_status(camera=False, esp32=False))
                time.sleep(1)
                continue

            self.root.after(0, lambda: self.gui.set_connection_status(camera=True, esp32=True))

            if self.recognition_active:
                self._process_frame(frame)

            self.root.after(0, lambda f=frame.copy(): self.gui.update_frame(f))
            time.sleep(config.CAM_POLL_INTERVAL)

    def _process_frame(self, frame):
        results = self.engine.recognize_frame(frame)

        for face in results:
            top, right, bottom, left = face["box"]
            student_id = face["student_id"]
            info = face["info"]

            if student_id:
                cv2.rectangle(frame, (left, top), (right, bottom), (46, 204, 113), 2)
                cv2.putText(frame, info["Name"].upper(), (left, bottom + 20),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            else:
                cv2.rectangle(frame, (left, top), (right, bottom), (231, 76, 60), 2)
                cv2.putText(frame, "UNKNOWN", (left, bottom + 20),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

            # cooldown so the same face isn't reprocessed every single frame
            key = student_id or "unknown"
            now = time.time()
            last = self.last_seen.get(key, 0)
            if now - last < config.RECOGNITION_COOLDOWN_SECONDS:
                continue
            self.last_seen[key] = now

            self._handle_recognition_result(student_id, info)

    def _handle_recognition_result(self, student_id, info):
        result = attendance.process_recognition(student_id, info)

        event = result["event"]
        if event == "recorded":
            message = f"Attendance Recorded\n{result['name']}\n{result['time']}"
        elif event == "already_recorded":
            message = f"Attendance Already Recorded\n{result['name']}\n{result['message']}"
        else:
            message = "Unknown Person"

        self.root.after(0, lambda: self.gui.show_banner(message, event))

        if event in ("recorded", "already_recorded"):
            self.root.after(0, lambda: self.gui.update_last_recognized(
                result["student_id"], result["name"],
                info.get("Department", "") if info else "",
                info.get("Section", "") if info else "",
                result["time"],
            ))
            self.mqtt.publish_student(result)
        else:
            self.mqtt.publish_unknown()

        self.mqtt.publish_status(message.replace("\n", " | "))

        if event == "recorded":
            self.root.after(0, lambda: self.gui.update_stats(attendance.get_stats()))
            self.mqtt.publish_stats(attendance.get_stats())

    # ------------------------------------------------------------------
    # MQTT callbacks (Node-RED)
    # ------------------------------------------------------------------
    def handle_control_command(self, command):
        """Node-RED published to attendance/control: start | stop | refresh"""
        command = (command or "").strip().lower()
        print(f"[main] Control command received: {command}")
        if command == "start":
            self.recognition_active = True
            self.root.after(0, lambda: self.gui.show_banner("Recognition Started", "info"))
        elif command == "stop":
            self.recognition_active = False
            self.root.after(0, lambda: self.gui.show_banner("Recognition Stopped", "info"))
        elif command == "refresh":
            self.engine.load_known_faces()
            self.root.after(0, lambda: self.gui.update_stats(attendance.get_stats()))
            self.mqtt.publish_stats(attendance.get_stats())

    def handle_mqtt_status(self, connected):
        self.root.after(0, lambda: self.gui.set_connection_status(mqtt_ok=connected))

    # ------------------------------------------------------------------
    # Background periodic stats broadcast (for Node-RED dashboard)
    # ------------------------------------------------------------------
    def _stats_loop(self):
        while self.running:
            stats = attendance.get_stats()
            self.mqtt.publish_stats(stats)
            time.sleep(10)

    # ------------------------------------------------------------------
    def shutdown(self):
        self.running = False
        self.mqtt.disconnect()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    app = AttendanceApp()
    app.run()
