import os
import pickle

import cv2
import numpy as np


DATA_DIR = "data"
CASCADE_PATH = os.path.join(DATA_DIR, "haarcascade_frontalface_default.xml")

TARGET_SAMPLES = 100
MIN_SAMPLES_TO_SAVE = 30
CAPTURE_EVERY_N_FRAMES = 3
FACE_SIZE = (50, 50)  # keep consistent with recognizer


def preprocess_face_bgr(face_bgr: np.ndarray) -> np.ndarray:
    """
    Lighting-robust preprocessing that keeps 3 channels so it stays compatible
    with the existing (flattened) training format.
    Returns a float32 vector in [0,1] with shape (FACE_SIZE[0]*FACE_SIZE[1]*3,).
    """
    face_bgr = cv2.resize(face_bgr, FACE_SIZE, interpolation=cv2.INTER_AREA)

    # CLAHE on luminance channel for varying lighting
    lab = cv2.cvtColor(face_bgr, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    l = clahe.apply(l)
    lab = cv2.merge((l, a, b))
    face_bgr = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)

    vec = face_bgr.reshape(-1).astype(np.float32) / 255.0
    return vec


def main() -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    facedetect = cv2.CascadeClassifier(CASCADE_PATH)
    if facedetect.empty():
        raise RuntimeError(f"Failed to load cascade at '{CASCADE_PATH}'.")

    name = input("Enter Your Name: ").strip()
    if not name:
        raise ValueError("Name cannot be empty.")

    video = cv2.VideoCapture(0)
    if not video.isOpened():
        raise RuntimeError("Could not open webcam (index 0).")

    samples: list[np.ndarray] = []
    frame_i = 0

    while True:
        ret, frame = video.read()
        if not ret:
            break

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        # Help detection under varying lighting
        gray = cv2.equalizeHist(gray)

        faces = facedetect.detectMultiScale(gray, scaleFactor=1.2, minNeighbors=5)
        if len(faces) > 0:
            # Pick the largest face (better for single-user registration)
            x, y, w, h = max(faces, key=lambda r: r[2] * r[3])
            x0, y0 = max(0, x), max(0, y)
            x1, y1 = min(frame.shape[1], x + w), min(frame.shape[0], y + h)
            face_bgr = frame[y0:y1, x0:x1]

            if frame_i % CAPTURE_EVERY_N_FRAMES == 0 and len(samples) < TARGET_SAMPLES:
                samples.append(preprocess_face_bgr(face_bgr))

            cv2.rectangle(frame, (x0, y0), (x1, y1), (50, 50, 255), 2)

        cv2.putText(
            frame,
            f"Samples: {len(samples)}/{TARGET_SAMPLES}  (q to quit)",
            (10, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (255, 255, 255),
            2,
        )
        cv2.imshow("Register Face", frame)

        k = cv2.waitKey(1) & 0xFF
        if k == ord("q") or len(samples) >= TARGET_SAMPLES:
            break

        frame_i += 1

    video.release()
    cv2.destroyAllWindows()

    if len(samples) < MIN_SAMPLES_TO_SAVE:
        print(f"Not enough samples collected ({len(samples)}). Try again in better lighting.")
        return

    faces_data = np.asarray(samples, dtype=np.float32)
    labels = [name] * len(samples)

    names_path = os.path.join(DATA_DIR, "names.pkl")
    faces_path = os.path.join(DATA_DIR, "faces_data.pkl")

    if os.path.exists(names_path):
        with open(names_path, "rb") as f:
            existing_names = pickle.load(f)
        existing_names = list(existing_names)
        existing_names.extend(labels)
    else:
        existing_names = labels

    if os.path.exists(faces_path):
        with open(faces_path, "rb") as f:
            existing_faces = pickle.load(f)
        existing_faces = np.asarray(existing_faces)
        if existing_faces.dtype != np.float32 or (existing_faces.max() > 1.0):
            existing_faces = existing_faces.astype(np.float32)
            if existing_faces.max() > 1.0:
                existing_faces = existing_faces / 255.0
        existing_faces = np.vstack([existing_faces, faces_data])
    else:
        existing_faces = faces_data

    with open(names_path, "wb") as f:
        pickle.dump(existing_names, f)
    with open(faces_path, "wb") as f:
        pickle.dump(existing_faces, f)

    print(f"Saved {len(samples)} samples for '{name}'.")


if __name__ == "__main__":
    main()