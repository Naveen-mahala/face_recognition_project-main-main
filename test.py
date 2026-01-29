from __future__ import annotations

import os
import pickle
import time
from collections import deque
from datetime import datetime

import cv2
import numpy as np
from sklearn.neighbors import KNeighborsClassifier

from attendance_utils import punch_in, punch_out

try:
    from win32com.client import Dispatch
except Exception:  # pragma: no cover
    Dispatch = None


DATA_DIR = "data"
CASCADE_PATH = os.path.join(DATA_DIR, "haarcascade_frontalface_default.xml")

FACE_SIZE = (50, 50)  # must match registration
N_NEIGHBORS = 5

# Basic attempt at spoof prevention:
# Require small natural motion (frame-to-frame changes) before allowing punch in/out.
LIVENESS_FRAMES = 8
LIVENESS_DIFF_THRESHOLD = 2.5  # mean abs pixel diff in [0..255] on 80x80 grayscale crops

# Prevent repeat logging on key spam
ACTION_COOLDOWN_SECONDS = 3.0


def speak(text: str) -> None:
    if Dispatch is None:
        return
    try:
        Dispatch(("SAPI.SpVoice")).Speak(text)
    except Exception:
        pass


def preprocess_face_bgr(face_bgr: np.ndarray) -> np.ndarray:
    """Same preprocessing as registration; outputs float32 vector in [0,1]."""
    face_bgr = cv2.resize(face_bgr, FACE_SIZE, interpolation=cv2.INTER_AREA)
    lab = cv2.cvtColor(face_bgr, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    l = clahe.apply(l)
    lab = cv2.merge((l, a, b))
    face_bgr = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
    return face_bgr.reshape(-1).astype(np.float32) / 255.0


def compute_unknown_threshold(knn: KNeighborsClassifier, faces: np.ndarray) -> float:
    """
    Derive an "unknown" distance threshold from training data:
    use the 95th percentile of each sample's 2nd-nearest neighbor distance.
    """
    try:
        dists, _ = knn.kneighbors(faces, n_neighbors=min(2, len(faces)), return_distance=True)
        if dists.shape[1] < 2:
            # only one sample in dataset
            return 999.0
        second_nn = dists[:, 1]
        p95 = float(np.percentile(second_nn, 95))
        return max(1.0, p95 * 1.35)
    except Exception:
        return 15.0


def liveness_ok(face_gray_small_history: deque[np.ndarray]) -> tuple[bool, float]:
    if len(face_gray_small_history) < 2:
        return False, 0.0
    diffs = []
    prev = face_gray_small_history[0]
    for cur in list(face_gray_small_history)[1:]:
        diffs.append(float(np.mean(np.abs(cur.astype(np.float32) - prev.astype(np.float32)))))
        prev = cur
    score = float(np.mean(diffs)) if diffs else 0.0
    return score >= LIVENESS_DIFF_THRESHOLD, score


def main() -> None:
    facedetect = cv2.CascadeClassifier(CASCADE_PATH)
    if facedetect.empty():
        raise RuntimeError(f"Failed to load cascade at '{CASCADE_PATH}'.")

    names_path = os.path.join(DATA_DIR, "names.pkl")
    faces_path = os.path.join(DATA_DIR, "faces_data.pkl")
    if not (os.path.exists(names_path) and os.path.exists(faces_path)):
        raise RuntimeError("Training data not found. Run add_faces.py to register users first.")

    with open(names_path, "rb") as f:
        labels = list(pickle.load(f))
    with open(faces_path, "rb") as f:
        faces = np.asarray(pickle.load(f))

    faces = faces.astype(np.float32)
    if faces.size == 0:
        raise RuntimeError("faces_data.pkl is empty. Run add_faces.py again.")
    if faces.max() > 1.0:
        faces = faces / 255.0

    print("Shape of Faces matrix -->", faces.shape)

    knn = KNeighborsClassifier(n_neighbors=min(N_NEIGHBORS, len(labels)))
    knn.fit(faces, labels)
    unknown_threshold = compute_unknown_threshold(knn, faces)
    print(f"Unknown face threshold (distance): {unknown_threshold:.2f}")

    img_background = cv2.imread("background.jpg")

    video = cv2.VideoCapture(0)
    if not video.isOpened():
        raise RuntimeError("Could not open webcam (index 0).")

    face_gray_hist: deque[np.ndarray] = deque(maxlen=LIVENESS_FRAMES)
    last_action_at: dict[tuple[str, str], float] = {}

    current_name: str | None = None
    current_dist: float | None = None
    current_live: bool = False
    current_live_score: float = 0.0

    while True:
        ret, frame = video.read()
        if not ret:
            break

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gray = cv2.equalizeHist(gray)
        faces_rects = facedetect.detectMultiScale(gray, scaleFactor=1.2, minNeighbors=5)

        current_name = None
        current_dist = None
        current_live = False
        current_live_score = 0.0

        if len(faces_rects) > 0:
            x, y, w, h = max(faces_rects, key=lambda r: r[2] * r[3])
            x0, y0 = max(0, x), max(0, y)
            x1, y1 = min(frame.shape[1], x + w), min(frame.shape[0], y + h)

            face_bgr = frame[y0:y1, x0:x1]
            vec = preprocess_face_bgr(face_bgr).reshape(1, -1)
            pred = knn.predict(vec)[0]
            dist = float(knn.kneighbors(vec, n_neighbors=1, return_distance=True)[0][0][0])

            name = str(pred)
            if dist > unknown_threshold:
                name = "Unknown"

            # liveness uses grayscale crop (bigger) to measure motion
            face_gray_small = cv2.resize(gray[y0:y1, x0:x1], (80, 80), interpolation=cv2.INTER_AREA)
            face_gray_hist.append(face_gray_small)
            live, live_score = liveness_ok(face_gray_hist)

            current_name = name
            current_dist = dist
            current_live = live
            current_live_score = live_score

            # draw overlay
            cv2.rectangle(frame, (x0, y0), (x1, y1), (50, 50, 255), 2)
            label = f"{name}  d={dist:.2f}"
            cv2.rectangle(frame, (x0, y0 - 45), (x1, y0), (50, 50, 255), -1)
            cv2.putText(frame, label, (x0, y0 - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

            live_txt = f"Liveness: {'OK' if live else 'FAIL'} ({live_score:.2f})"
            cv2.putText(frame, live_txt, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0) if live else (0, 0, 255), 2)
        else:
            face_gray_hist.clear()
            cv2.putText(frame, "No face detected", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)

        # show in background frame if possible
        if img_background is not None and img_background.shape[0] >= 162 + 480 and img_background.shape[1] >= 55 + 640:
            resized = cv2.resize(frame, (640, 480))
            img_background[162 : 162 + 480, 55 : 55 + 640] = resized
            cv2.imshow("Attendance", img_background)
        else:
            cv2.imshow("Attendance", frame)

        k = cv2.waitKey(1) & 0xFF
        if k == ord("q"):
            break

        if k in (ord("i"), ord("o")):
            ts = time.time()
            date_str = datetime.fromtimestamp(ts).strftime("%d-%m-%Y")
            time_str = datetime.fromtimestamp(ts).strftime("%H:%M:%S")

            if current_name is None or current_name == "Unknown":
                speak("Unknown face. Cannot mark attendance.")
                continue

            if not current_live:
                speak("Liveness check failed. Try moving slightly or blinking.")
                continue

            action = "in" if k == ord("i") else "out"
            key = (action, current_name)
            last_ts = last_action_at.get(key, 0.0)
            if ts - last_ts < ACTION_COOLDOWN_SECONDS:
                continue
            last_action_at[key] = ts

            if action == "in":
                result = punch_in(date_str=date_str, name=current_name, time_str=time_str)
                speak("Punch in recorded." if result.status == "recorded" else "Already punched in.")
            else:
                result = punch_out(date_str=date_str, name=current_name, time_str=time_str)
                if result.status == "recorded":
                    speak("Punch out recorded.")
                elif result.status == "created_out_without_in":
                    speak("Punch out recorded without punch in.")
                else:
                    speak("Already punched out.")

    video.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()

