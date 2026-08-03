"""
csv_manager.py
--------------
All CSV reading/writing lives here so the rest of the app never touches
pandas or file paths directly. Handles missing/malformed files gracefully,
per the "Important Data Handling" and "Error Handling" requirements.
"""

import os
import pandas as pd
from datetime import datetime

import config


def ensure_data_files():
    """Create data/ folder and CSV files (with headers only) if they don't exist.
    Never deletes or overwrites an existing Attendance.csv."""
    os.makedirs(config.DATA_DIR, exist_ok=True)

    if not os.path.exists(config.STUDENTS_CSV):
        pd.DataFrame(columns=config.STUDENTS_COLUMNS).to_csv(config.STUDENTS_CSV, index=False)
        print(f"[csv_manager] Created empty {config.STUDENTS_CSV} — add your students.")

    if not os.path.exists(config.ATTENDANCE_CSV):
        pd.DataFrame(columns=config.ATTENDANCE_COLUMNS).to_csv(config.ATTENDANCE_CSV, index=False)
        print(f"[csv_manager] Created new {config.ATTENDANCE_CSV}.")


def load_students():
    """Return students.csv as a DataFrame. Returns an empty (but correctly
    columned) DataFrame if the file is missing or malformed."""
    try:
        df = pd.read_csv(config.STUDENTS_CSV, dtype=str)
        missing_cols = [c for c in config.STUDENTS_COLUMNS if c not in df.columns]
        if missing_cols:
            print(f"[csv_manager] students.csv missing columns {missing_cols}; using what is available.")
            for c in missing_cols:
                df[c] = ""
        return df.fillna("")
    except FileNotFoundError:
        print("[csv_manager] students.csv not found. Creating an empty one.")
        ensure_data_files()
        return pd.DataFrame(columns=config.STUDENTS_COLUMNS)
    except Exception as e:
        print(f"[csv_manager] Could not read students.csv ({e}). Using an empty student list.")
        return pd.DataFrame(columns=config.STUDENTS_COLUMNS)


def load_attendance():
    """Return Attendance.csv as a DataFrame, WITHOUT deleting existing history."""
    try:
        df = pd.read_csv(config.ATTENDANCE_CSV, dtype=str)
        missing_cols = [c for c in config.ATTENDANCE_COLUMNS if c not in df.columns]
        for c in missing_cols:
            df[c] = ""
        return df.fillna("")
    except FileNotFoundError:
        ensure_data_files()
        return pd.DataFrame(columns=config.ATTENDANCE_COLUMNS)
    except Exception as e:
        print(f"[csv_manager] Could not read Attendance.csv ({e}). Starting from an empty in-memory table "
              f"(the file on disk is left untouched).")
        return pd.DataFrame(columns=config.ATTENDANCE_COLUMNS)


def has_attendance_today(student_id: str, date_str: str) -> bool:
    """Uniqueness check: Student_ID + Date. This is the ONLY rule used to
    decide whether a record already exists — never just the name."""
    df = load_attendance()
    if df.empty:
        return False
    match = df[(df["Student_ID"] == student_id) & (df["Date"] == date_str)]
    return not match.empty


def get_todays_record(student_id: str, date_str: str):
    """Return the existing attendance row (as a dict) for this student today, or None."""
    df = load_attendance()
    if df.empty:
        return None
    match = df[(df["Student_ID"] == student_id) & (df["Date"] == date_str)]
    if match.empty:
        return None
    return match.iloc[0].to_dict()


def append_attendance(student_id, name, department, section, date_str, time_str, status="Present"):
    """Append a single attendance row. Safe to call repeatedly; caller is
    expected to have already checked has_attendance_today()."""
    row = {
        "Student_ID": student_id,
        "Name": name,
        "Department": department,
        "Section": section,
        "Date": date_str,
        "Time": time_str,
        "Status": status,
    }
    df = load_attendance()
    df = pd.concat([df, pd.DataFrame([row])], ignore_index=True)
    df.to_csv(config.ATTENDANCE_CSV, index=False)
    return row


def todays_stats(date_str: str = None):
    """Compute total/present/absent/percentage for the given date (default: today)."""
    if date_str is None:
        date_str = datetime.now().strftime(config.DATE_FORMAT)

    students_df = load_students()
    attendance_df = load_attendance()

    total = len(students_df)
    if attendance_df.empty:
        present = 0
    else:
        todays = attendance_df[attendance_df["Date"] == date_str]
        present = todays["Student_ID"].nunique()

    absent = max(total - present, 0)
    percentage = round((present / total) * 100, 1) if total > 0 else 0.0

    return {
        "date": date_str,
        "total": total,
        "present": present,
        "absent": absent,
        "percentage": percentage,
    }


def search_attendance(student_id=None, name=None, date=None):
    """Filter attendance history for the GUI / Node-RED search & filter features."""
    df = load_attendance()
    if df.empty:
        return df
    if student_id:
        df = df[df["Student_ID"].str.contains(student_id, case=False, na=False)]
    if name:
        df = df[df["Name"].str.contains(name, case=False, na=False)]
    if date:
        df = df[df["Date"] == date]
    return df
