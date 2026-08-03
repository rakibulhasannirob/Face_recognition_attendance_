"""
face_recognition_module.py
---------------------------
This keeps the core idea from your original script (OpenCV + face_recognition
for encoding and comparing faces) but:

  * links each face encoding to a Student_ID via students.csv instead of just
    a filename-derived "classAName"
  * skips images that are missing or that contain no detectable face instead
    of crashing with an IndexError
  * exposes recognize() so the rest of the app just gets a clean result back
"""

import os
import cv2
import numpy as np
from PIL import Image
import face_recognition

import config
import csv_manager

try:
    import pillow_heif
    pillow_heif.register_heif_opener()
    HEIC_SUPPORTED = True
except ImportError:
    HEIC_SUPPORTED = False


def load_image_as_rgb(image_path):
    """Load a registration photo as an (H, W, 3) uint8 RGB array, trying
    several loaders in order so odd formats don't crash the app or silently
    fail. Returns None (with a printed reason) only if every loader fails.

    Order:
      1. PIL — handles far more real-world JPEG/PNG variants (CMYK, alpha,
         odd color profiles, EXIF-rotated) than cv2.imread does. HEIC also
         works here if pillow-heif is installed.
      2. cv2.imread — fallback for anything PIL itself can't open.
    """
    # 1. PIL (with HEIC support if available)
    try:
        with Image.open(image_path) as im:
            im = im.convert("RGB")
            return np.array(im, dtype=np.uint8)
    except Exception as e:
        pil_error = e

    # 2. cv2 fallback
    try:
        img = cv2.imread(image_path, cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError("cv2.imread returned None")
        if img.dtype != np.uint8:
            img = cv2.convertScaleAbs(img)
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        return np.ascontiguousarray(rgb, dtype=np.uint8)
    except Exception as cv_error:
        name = os.path.basename(image_path)
        hint = ""
        if name.lower().endswith((".heic", ".heif")) and not HEIC_SUPPORTED:
            hint = " (HEIC file — run: pip install pillow-heif)"
        print(f"[face_recognition_module] WARNING: could not load '{name}' "
              f"(PIL: {pil_error}; cv2: {cv_error}).{hint} Skipping.")
        return None


class FaceRecognitionEngine:
    def __init__(self):
        self.student_ids = []       # parallel list -> Student_ID
        self.encodings = []         # parallel list -> 128-d face encoding
        self.students_df = None
        self.load_known_faces()

    def load_known_faces(self):
        """Read students.csv, load each linked image from images/, and build
        the list of known encodings. Missing images / undetectable faces are
        skipped with a warning instead of crashing the whole app."""
        self.students_df = csv_manager.load_students()
        self.student_ids = []
        self.encodings = []

        if self.students_df.empty:
            print("[face_recognition_module] No students registered yet (students.csv is empty).")
            return

        for _, row in self.students_df.iterrows():
            student_id = row.get("Student_ID", "").strip()
            image_name = row.get("Image", "").strip()
            if not student_id or not image_name:
                continue

            image_path = os.path.join(config.IMAGES_DIR, image_name)
            if not os.path.exists(image_path):
                print(f"[face_recognition_module] WARNING: image '{image_name}' for {student_id} not found. Skipping.")
                continue

            rgb_img = load_image_as_rgb(image_path)
            if rgb_img is None:
                continue  # load_image_as_rgb already printed a WARNING with the reason

            try:
                face_encs = face_recognition.face_encodings(rgb_img)
            except Exception as e:
                print(f"[face_recognition_module] WARNING: '{image_name}' could not be processed ({e}). Skipping.")
                continue

            if len(face_encs) == 0:
                print(f"[face_recognition_module] WARNING: no face detected in '{image_name}'. Skipping.")
                continue

            self.student_ids.append(student_id)
            self.encodings.append(face_encs[0])

        print(f"[face_recognition_module] Loaded {len(self.encodings)} known face(s).")

    def get_student_info(self, student_id):
        """Return dict with Name/Department/Section for a given Student_ID."""
        row = self.students_df[self.students_df["Student_ID"] == student_id]
        if row.empty:
            return None
        row = row.iloc[0]
        return {
            "Student_ID": student_id,
            "Name": row.get("Name", ""),
            "Department": row.get("Department", ""),
            "Section": row.get("Section", ""),
        }

    def recognize_frame(self, frame):
        """Detect + recognize all faces in a BGR OpenCV frame.

        Returns a list of dicts, one per detected face:
            {
              "box": (top, right, bottom, left)  # scaled to original frame
              "student_id": str or None          # None -> unknown
              "info": dict or None
            }
        Handles 'no face detected' (empty list) and 'multiple faces detected'
        (multiple entries in the returned list) naturally.
        """
        results = []
        try:
            small = cv2.resize(frame, (0, 0), None, config.FRAME_RESIZE_SCALE, config.FRAME_RESIZE_SCALE)
            if small.dtype != np.uint8:
                small = cv2.convertScaleAbs(small)
            small_rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
            small_rgb = np.ascontiguousarray(small_rgb, dtype=np.uint8)

            face_locations = face_recognition.face_locations(small_rgb)
            face_encodings = face_recognition.face_encodings(small_rgb, face_locations)
        except Exception as e:
            print(f"[face_recognition_module] Frame processing error: {e}")
            return results

        scale = int(1 / config.FRAME_RESIZE_SCALE)

        for encoding, location in zip(face_encodings, face_locations):
            top, right, bottom, left = [v * scale for v in location]
            student_id = None
            info = None

            if self.encodings:
                matches = face_recognition.compare_faces(
                    self.encodings, encoding, tolerance=config.FACE_MATCH_TOLERANCE
                )
                distances = face_recognition.face_distance(self.encodings, encoding)
                if len(distances) > 0:
                    best_index = int(np.argmin(distances))
                    if matches[best_index]:
                        student_id = self.student_ids[best_index]
                        info = self.get_student_info(student_id)

            results.append({
                "box": (top, right, bottom, left),
                "student_id": student_id,
                "info": info,
            })

        return results
