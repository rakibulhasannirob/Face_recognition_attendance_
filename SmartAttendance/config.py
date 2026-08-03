"""
config.py
---------
Central place for every path, constant, and setting used across the project.
Change values here instead of hunting through every module.
"""

import os

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
IMAGES_DIR = os.path.join(BASE_DIR, "images")

STUDENTS_CSV = os.path.join(DATA_DIR, "students.csv")
ATTENDANCE_CSV = os.path.join(DATA_DIR, "Attendance.csv")

# ---------------------------------------------------------------------------
# CSV schemas (used to create files / validate columns)
# ---------------------------------------------------------------------------
STUDENTS_COLUMNS = ["Student_ID", "Name", "Department", "Section", "Image"]
ATTENDANCE_COLUMNS = ["Student_ID", "Name", "Department", "Section", "Date", "Time", "Status"]

# ---------------------------------------------------------------------------
# Date / time formats
# ---------------------------------------------------------------------------
DATE_FORMAT = "%d-%m-%Y"
TIME_FORMAT = "%H:%M:%S"
DISPLAY_TIME_FORMAT = "%I:%M %p"  # e.g. 10:32 AM

# ---------------------------------------------------------------------------
# Camera / face recognition
# ---------------------------------------------------------------------------
# The ESP32-CAM IS the camera — it serves JPEG snapshots over HTTP
# (see esp32/esp32_cam_server.ino) and the PC just pulls frames from this
# URL, the same way the original script did with cam-hi.jpg.
ESP32_CAM_URL = "http://192.168.78.15/cam-lo.jpg"
CAM_FETCH_TIMEOUT = 3        # seconds before a snapshot fetch counts as failed
CAM_POLL_INTERVAL = 0.3      # seconds between snapshot pulls (~3 fps is plenty for attendance)
FRAME_RESIZE_SCALE = 0.5     # scale used internally for faster face detection
FACE_MATCH_TOLERANCE = 0.5   # lower = stricter matching (face_recognition default 0.6)
RECOGNITION_COOLDOWN_SECONDS = 5  # avoid re-processing the same face every frame

# ---------------------------------------------------------------------------
# MQTT (optional — only used to feed the Node-RED dashboard, not required
# for recognition itself since the ESP32-CAM is pulled over plain HTTP)
# ---------------------------------------------------------------------------
MQTT_BROKER_HOST = "localhost"      # Mosquitto broker address
MQTT_BROKER_PORT = 1883
MQTT_CLIENT_ID = "smart-attendance-pc"
MQTT_KEEPALIVE = 60

# Topics (all published by the PC app — the ESP32-CAM itself speaks plain
# HTTP only and never touches MQTT)
TOPIC_STATUS = "attendance/status"      # PC -> world : system / recognition status
TOPIC_STUDENT = "attendance/student"    # PC -> world : recognized student details (JSON)
TOPIC_UNKNOWN = "attendance/unknown"    # PC -> world : unknown face detected
TOPIC_CONTROL = "attendance/control"    # Node-RED -> PC : start/stop/refresh commands
TOPIC_STATS = "attendance/stats"        # PC -> world : today's totals (JSON, periodic)

# ---------------------------------------------------------------------------
# GUI
# ---------------------------------------------------------------------------
APP_TITLE = "SMART FACE RECOGNITION ATTENDANCE SYSTEM"
COLOR_RECORDED = "#2ecc71"   # green
COLOR_ALREADY = "#f1c40f"    # yellow
COLOR_UNKNOWN = "#e74c3c"    # red
COLOR_INFO = "#3498db"       # blue/gray
