"""
gui.py
------
Simple, professional Tkinter GUI (no paid/cloud UI framework needed).

Shows: title, clock, camera preview, ESP32/MQTT/Camera status, last
recognized student, today's stats, and color-coded recognition status.
"""

import tkinter as tk
from tkinter import ttk
from datetime import datetime
from PIL import Image, ImageTk
import cv2

import config


class AttendanceGUI:
    def __init__(self, root, on_close=None):
        self.root = root
        self.on_close = on_close
        self.root.title(config.APP_TITLE)
        self.root.geometry("1000x650")
        self.root.configure(bg="#1e272e")
        self.root.protocol("WM_DELETE_WINDOW", self._handle_close)

        self._build_layout()
        self._tick_clock()

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------
    def _build_layout(self):
        header = tk.Frame(self.root, bg="#0f1620")
        header.pack(fill="x")

        tk.Label(header, text=config.APP_TITLE, font=("Segoe UI", 18, "bold"),
                 fg="white", bg="#0f1620", pady=12).pack(side="left", padx=20)

        self.clock_label = tk.Label(header, text="", font=("Segoe UI", 12),
                                     fg="#95a5a6", bg="#0f1620")
        self.clock_label.pack(side="right", padx=20)

        body = tk.Frame(self.root, bg="#1e272e")
        body.pack(fill="both", expand=True, padx=15, pady=15)

        # Left: camera preview
        left = tk.Frame(body, bg="#1e272e")
        left.pack(side="left", fill="both", expand=True)

        self.camera_label = tk.Label(left, bg="black", text="Camera not started",
                                      fg="white", font=("Segoe UI", 12))
        self.camera_label.pack(fill="both", expand=True)

        # Right: status + stats panels
        right = tk.Frame(body, bg="#1e272e", width=340)
        right.pack(side="right", fill="y", padx=(15, 0))
        right.pack_propagate(False)

        # Connection status panel
        status_frame = tk.LabelFrame(right, text="System Status", fg="white", bg="#2f3640",
                                      font=("Segoe UI", 11, "bold"), padx=10, pady=10)
        status_frame.pack(fill="x", pady=(0, 10))

        self.esp32_status = self._status_row(status_frame, "ESP32:")
        self.mqtt_status = self._status_row(status_frame, "MQTT:")
        self.camera_status = self._status_row(status_frame, "Camera:")

        # Today's attendance panel
        stats_frame = tk.LabelFrame(right, text="Today's Attendance", fg="white", bg="#2f3640",
                                     font=("Segoe UI", 11, "bold"), padx=10, pady=10)
        stats_frame.pack(fill="x", pady=(0, 10))

        self.total_label = self._stat_row(stats_frame, "Total Students:")
        self.present_label = self._stat_row(stats_frame, "Present:")
        self.absent_label = self._stat_row(stats_frame, "Absent:")
        self.percentage_label = self._stat_row(stats_frame, "Attendance:")

        # Last recognized student panel
        last_frame = tk.LabelFrame(right, text="Last Recognized Student", fg="white", bg="#2f3640",
                                    font=("Segoe UI", 11, "bold"), padx=10, pady=10)
        last_frame.pack(fill="x", pady=(0, 10))

        self.last_id = self._stat_row(last_frame, "ID:")
        self.last_name = self._stat_row(last_frame, "Name:")
        self.last_dept = self._stat_row(last_frame, "Department:")
        self.last_section = self._stat_row(last_frame, "Section:")
        self.last_time = self._stat_row(last_frame, "Time:")

        # Status banner (color coded)
        self.banner = tk.Label(right, text="System Ready", font=("Segoe UI", 13, "bold"),
                                bg=config.COLOR_INFO, fg="white", pady=14)
        self.banner.pack(fill="x", pady=(5, 0))

    def _status_row(self, parent, label_text):
        row = tk.Frame(parent, bg="#2f3640")
        row.pack(fill="x", pady=2)
        tk.Label(row, text=label_text, fg="#dcdde1", bg="#2f3640",
                 font=("Segoe UI", 10), width=10, anchor="w").pack(side="left")
        value = tk.Label(row, text="Disconnected", fg=config.COLOR_UNKNOWN, bg="#2f3640",
                          font=("Segoe UI", 10, "bold"))
        value.pack(side="left")
        return value

    def _stat_row(self, parent, label_text):
        row = tk.Frame(parent, bg="#2f3640")
        row.pack(fill="x", pady=2)
        tk.Label(row, text=label_text, fg="#dcdde1", bg="#2f3640",
                 font=("Segoe UI", 10), width=14, anchor="w").pack(side="left")
        value = tk.Label(row, text="-", fg="white", bg="#2f3640", font=("Segoe UI", 10, "bold"))
        value.pack(side="left")
        return value

    def _handle_close(self):
        if self.on_close:
            self.on_close()
        self.root.destroy()

    # ------------------------------------------------------------------
    # Live updates (safe to call from the camera thread via root.after)
    # ------------------------------------------------------------------
    def _tick_clock(self):
        self.clock_label.config(text=datetime.now().strftime("%A, %d %B %Y  %I:%M:%S %p"))
        self.root.after(1000, self._tick_clock)

    def update_frame(self, frame):
        """frame: BGR OpenCV image."""
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        img = Image.fromarray(rgb)
        # Fit to label size while keeping aspect ratio reasonably.
        img = img.resize((640, 480))
        imgtk = ImageTk.PhotoImage(image=img)
        self.camera_label.imgtk = imgtk  # keep a reference!
        self.camera_label.configure(image=imgtk, text="")

    def set_connection_status(self, esp32=None, mqtt_ok=None, camera=None):
        def set_val(label, ok):
            label.config(text="Connected" if ok else "Disconnected",
                         fg=config.COLOR_RECORDED if ok else config.COLOR_UNKNOWN)

        if esp32 is not None:
            set_val(self.esp32_status, esp32)
        if mqtt_ok is not None:
            set_val(self.mqtt_status, mqtt_ok)
        if camera is not None:
            set_val(self.camera_status, camera)

    def update_stats(self, stats: dict):
        self.total_label.config(text=str(stats.get("total", 0)))
        self.present_label.config(text=str(stats.get("present", 0)))
        self.absent_label.config(text=str(stats.get("absent", 0)))
        self.percentage_label.config(text=f"{stats.get('percentage', 0)}%")

    def update_last_recognized(self, student_id, name, department, section, time_str):
        self.last_id.config(text=student_id or "-")
        self.last_name.config(text=name or "-")
        self.last_dept.config(text=department or "-")
        self.last_section.config(text=section or "-")
        self.last_time.config(text=time_str or "-")

    def show_banner(self, message, event):
        """event: 'recorded' | 'already_recorded' | 'unknown' | 'info'"""
        color_map = {
            "recorded": config.COLOR_RECORDED,
            "already_recorded": config.COLOR_ALREADY,
            "unknown": config.COLOR_UNKNOWN,
            "info": config.COLOR_INFO,
        }
        self.banner.config(text=message, bg=color_map.get(event, config.COLOR_INFO))
