# Smart Face Recognition Attendance System

A university-project-friendly attendance system: **ESP32-CAM** (camera) +
**local PC** (face recognition) + **MQTT/Mosquitto** (optional dashboard
feed) + **Node-RED** (dashboard) + **CSV** (storage). No paid cloud services.

The ESP32-CAM **is** the camera — there is no separate entry sensor and no
status LED. It just serves JPEG snapshots over HTTP, exactly like your
original script's `cam-hi.jpg` URL; the PC pulls a frame, runs face
recognition on it, and that's what decides whether attendance gets recorded.

---

## 1. What changed from your original script

| Kept | Changed | Replaced |
|---|---|---|
| Core idea: OpenCV + `face_recognition` for encoding/comparing faces | Faces are now linked to a **Student_ID** via `students.csv`, not just a filename | The `markAttendance()` function — old version had a duplicate-check bug (it only appended a row *inside* the "not in nameList" check when actually the name was never in the list yet on that same loop, and it keyed only on **name**, so two students with the same name would collide) |
| The ESP32-CAM as the camera, pulled over HTTP via `cam-hi.jpg` — same idea as your original script | The endpoint is now served by a small, dedicated sketch (`esp32_cam_server.ino`) with clean `/cam-lo.jpg` and `/cam-hi.jpg` routes | `Attendance.csv` is **never deleted on startup** anymore (your original did `os.remove("Attendance.csv")` every run, wiping history) |
| The general "detect → encode → compare → draw box" pipeline | Attendance uniqueness is now **Student_ID + Date**, not name | One monolithic script → split into `config.py`, `csv_manager.py`, `face_recognition_module.py`, `attendance.py`, `mqtt_handler.py`, `gui.py`, `main.py` |

---

## 2. Project structure

```
SmartAttendance/
├── main.py                     # entry point — run this
├── config.py                   # all settings/paths/topics in one place
├── face_recognition_module.py  # loads student photos, encodes & matches faces
├── attendance.py                # scenario logic (A/B/C/D) + stats
├── mqtt_handler.py              # paho-mqtt wrapper (ESP32 + Node-RED comms)
├── csv_manager.py               # all CSV reading/writing
├── gui.py                       # Tkinter desktop GUI
├── requirements.txt
├── data/
│   ├── students.csv             # sample data — edit this
│   └── Attendance.csv           # created automatically, never wiped
├── images/
│   ├── README.txt
│   ├── john.jpg                 # <- add your own student photos here
│   └── jane.jpg
├── esp32/
│   └── esp32_cam_server.ino     # ESP32-CAM firmware — serves /cam-hi.jpg, /cam-lo.jpg
└── node-red/
    └── flows.json                # importable Node-RED dashboard
```

---

## 3. Install Python dependencies

Python 3.9–3.11 recommended (`face_recognition`/`dlib` wheels are easiest on these versions).

```bash
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux

pip install -r requirements.txt
```

`dlib` needs a C++ build toolchain on Windows. If `pip install dlib` fails, the
easiest fix is to install a prebuilt wheel, e.g.:

```bash
pip install https://github.com/jloh02/dlib/releases/download/v19.24/dlib-19.24.99-cp311-cp311-win_amd64.whl
```

(Pick the wheel matching your Python version, or install Visual Studio Build
Tools and let `pip install dlib` compile it from source.)

---

## 4. Register students

1. Add a photo per student to `images/` (see `images/README.txt` for tips).
2. Add a row per student to `data/students.csv`:

```csv
Student_ID,Name,Department,Section,Image
221-15-001,John Doe,CSE,C,john.jpg
221-15-002,Jane Smith,CSE,C,jane.jpg
```

The `Image` column is the filename inside `images/` — this is the link
between a face and a student's ID/Name/Department/Section.

---

## 5. Attendance.csv format

Created automatically on first run if missing. **Never deleted** by the app.

```csv
Student_ID,Name,Department,Section,Date,Time,Status
221-15-001,John Doe,CSE,C,27-07-2026,10:32:15,Present
```

**Uniqueness rule:** one row per `Student_ID` + `Date`. If John is seen again
later the same day, no new row is added — the GUI/MQTT just report "Already
Recorded". The next calendar day, a new row is allowed again.

---

## 6. Install & configure Mosquitto (MQTT broker)

This step is **only needed if you want the Node-RED dashboard** — the
ESP32-CAM itself never touches MQTT, it just serves JPEGs over plain HTTP.
The Python app is the only thing that talks to Mosquitto.

1. Download and install Mosquitto: https://mosquitto.org/download/
2. Start the broker (default config listens on port 1883):
   ```bash
   mosquitto -v
   ```
3. Since `config.py` already points `MQTT_BROKER_HOST` at `localhost`, this
   works out of the box as long as Python and Node-RED run on the same PC as
   the broker — no extra network configuration is required.

---

## 7. MQTT topics & message format

These are only used for the optional Node-RED dashboard — all of them are
published/subscribed by the Python app; the ESP32-CAM is not involved.

| Topic | Direction | Payload | Purpose |
|---|---|---|---|
| `attendance/status` | PC → all | plain text | Human-readable status line |
| `attendance/student` | PC → all | JSON: `{"event","student_id","name","time","message"}` | Full recognition result |
| `attendance/unknown` | PC → all | `"Unknown Person"` | Unrecognized face seen |
| `attendance/control` | Node-RED → PC | `"start"` / `"stop"` / `"refresh"` | Remote control of recognition loop |
| `attendance/stats` | PC → all | JSON: `{"date","total","present","absent","percentage"}` | Live dashboard stats, published every 10s and after each new record |

All JSON payloads use plain JSON so Node-RED's `mqtt in` node (with output set
to `json`) parses them automatically — no manual parsing needed there.

---

## 8. Flash the ESP32-CAM

1. Install the ESP32 board package first: **File → Preferences → Additional
   Board URLs** →
   `https://raw.githubusercontent.com/espressif/arduino-esp32/gh-pages/package_esp32_index.json`.
2. Install the **esp32cam** library (by yoursunny) via Library Manager.
3. Open `esp32/esp32_cam_server.ino` and edit the top of the file:
   ```cpp
   const char* WIFI_SSID = "YOUR_WIFI_SSID";
   const char* WIFI_PASS = "YOUR_WIFI_PASSWORD";
   ```
4. Select **Board: "AI Thinker ESP32-CAM"**.
5. To upload: connect **GPIO0 to GND**, press the board's RESET button, then
   click Upload in the Arduino IDE. When it finishes, disconnect GPIO0 from
   GND and press RESET again to boot normally.
6. Open the Serial Monitor (115200 baud). Once Wi-Fi connects, it prints the
   full snapshot URL, e.g. `http://192.168.0.8/cam-hi.jpg` — copy that IP
   into `ESP32_CAM_URL` in `config.py`.

---

## 9. Install & import the Node-RED dashboard

```bash
npm install -g --unsafe-perm node-red
node-red
```

1. Open `http://localhost:1880` in a browser.
2. Install the dashboard palette: **Menu (☰) → Manage palette → Install** →
   search `node-red-dashboard` → Install.
3. Import the flow: **Menu (☰) → Import** → select
   `node-red/flows.json` → Deploy.
4. Open the dashboard UI at `http://localhost:1880/ui`.

The dashboard shows connection status, live stats, last recognized student,
a recent-records table, and Start/Stop/Refresh buttons wired to
`attendance/control`.

To add date/ID/name filtering beyond what's provided, add an `ui_form` or
`ui_dropdown` node feeding a `function` node that filters the
`attendance_history` array kept in flow context (see the `fn_last_student`
node in the imported flow for where that array is maintained).

---

## 10. Run the whole system

1. Power on the ESP32-CAM (flashed with `esp32_cam_server.ino`) and note its
   IP address from the Serial Monitor.
2. Put that IP into `ESP32_CAM_URL` in `config.py`.
3. (Optional, for the dashboard) Start Mosquitto: `mosquitto -v`, then start
   Node-RED and open the dashboard.
4. Run the Python app:
   ```bash
   python main.py
   ```
5. The Tkinter window opens: camera preview (pulled from the ESP32-CAM),
   ESP32/MQTT/Camera status, today's stats, last recognized student, and a
   color-coded status banner (green = recorded, yellow = already recorded,
   red = unknown, blue = info).
6. Use the Node-RED dashboard buttons to Start/Stop recognition or Refresh
   the face database after adding new students.

---

## 11. Error handling built in

The app is designed not to crash on:

- ESP32-CAM unreachable at startup or disconnected mid-run (each failed snapshot fetch is retried automatically, GUI shows "Disconnected")
- MQTT broker not reachable (GUI shows "Disconnected"; app keeps running — the dashboard is optional, recognition itself doesn't need it)
- Missing/malformed `students.csv` or `Attendance.csv` (falls back to an empty table, logs a warning)
- A registered student's image file missing or containing no detectable face (that student is skipped, others still load)
- No face / multiple faces in a frame (loop just handles 0..N faces naturally)
- Unknown face (reported, nothing written to CSV)
- Duplicate attendance same day (blocked by the Student_ID+Date rule)

---

## 12. Notes for a university demo

- Keep the room lit evenly for reliable recognition.
- `RECOGNITION_COOLDOWN_SECONDS` in `config.py` stops the same person being
  reprocessed every frame — raise it if the banner flickers too fast.
- `FACE_MATCH_TOLERANCE` in `config.py` controls strictness (lower = stricter).
