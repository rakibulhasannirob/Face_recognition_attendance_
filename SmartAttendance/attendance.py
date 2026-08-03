"""
attendance.py
-------------
Implements the four required scenarios (A/B/C/D) on top of csv_manager:

  A) New student today             -> record saved, "Attendance Recorded"
  B) Same student, same day again  -> no duplicate row, "Already Recorded"
  C) Unknown face                  -> nothing saved, "Unknown Person"
  D) Same student, next day        -> new record allowed (different Date)
"""

from datetime import datetime

import config
import csv_manager


def process_recognition(student_id, info):
    """Given a recognized student_id + info dict (Name/Department/Section),
    decide which scenario applies and act on it.

    Returns a dict describing what happened, ready for the GUI / MQTT layer:
        {
          "event": "recorded" | "already_recorded" | "unknown",
          "student_id": ...,
          "name": ...,
          "time": "10:32 AM",          # human readable
          "message": "..."             # ready-to-display text
        }
    """
    now = datetime.now()
    date_str = now.strftime(config.DATE_FORMAT)
    time_str = now.strftime(config.TIME_FORMAT)
    display_time = now.strftime(config.DISPLAY_TIME_FORMAT)

    # Scenario C — unknown person
    if student_id is None or info is None:
        return {
            "event": "unknown",
            "student_id": None,
            "name": None,
            "time": display_time,
            "message": "Unknown Person",
        }

    name = info.get("Name", "")
    department = info.get("Department", "")
    section = info.get("Section", "")

    # Scenario B — already recorded today (Student_ID + Date uniqueness)
    existing = csv_manager.get_todays_record(student_id, date_str)
    if existing is not None:
        existing_time = existing.get("Time", "")
        existing_display_time = _to_display_time(existing_time)
        return {
            "event": "already_recorded",
            "student_id": student_id,
            "name": name,
            "time": existing_display_time,
            "message": f"Already recorded today at {existing_display_time}",
        }

    # Scenario A / D — new record (first time today, regardless of past days)
    csv_manager.append_attendance(student_id, name, department, section, date_str, time_str, status="Present")
    return {
        "event": "recorded",
        "student_id": student_id,
        "name": name,
        "time": display_time,
        "message": f"Attendance Recorded — {display_time}",
    }


def _to_display_time(time_str):
    """Convert a stored HH:MM:SS time string to '10:32 AM' style, safely."""
    try:
        t = datetime.strptime(time_str, config.TIME_FORMAT)
        return t.strftime(config.DISPLAY_TIME_FORMAT)
    except Exception:
        return time_str or "unknown time"


def get_stats():
    """Convenience wrapper used by GUI + MQTT stats publisher."""
    return csv_manager.todays_stats()
