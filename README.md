# Assignment: Face Authentication Attendance System (OpenCV + KNN)

This project implements a working **face authentication attendance system** that:
- **Registers** a user’s face (enrollment)
- **Identifies** the face from a live webcam feed
- Marks attendance as **Punch-in** and **Punch-out**

It is designed to:
- Work with **real camera input**
- Handle **varying lighting** (basic preprocessing)
- Include a **basic attempt at spoof prevention** (simple liveness check)

## Assignment requirements coverage

- **Register a user's face**: `add_faces.py` captures samples and updates `data/names.pkl` + `data/faces_data.pkl`
- **Identify the face**: `test.py` runs real-time detection + KNN classification
- **Mark Punch-in / Punch-out**: in `test.py`, press **i** (in) or **o** (out) to write to `Attendance/Attendance_DD-MM-YYYY.csv`
- **Real camera input**: OpenCV `VideoCapture(0)`
- **Varying lighting**: histogram equalization + CLAHE-based preprocessing (see below)
- **Spoof prevention (basic)**: liveness gate based on short-term motion in the face region (see below)

## Working demo (local or hosted)

### Local demo (recommended)

#### Prerequisites
- Windows (this project uses `pywin32` for voice prompts in `test.py`)
- Python 3.x
- A working webcam

#### Setup
```bash
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

#### 1) Register a person (capture training samples)
Run:
```bash
python add_faces.py
```

- Enter your name when prompted.
- The script captures up to **100** face samples (50×50) from your webcam.
- Press **q** to stop early (otherwise it stops automatically at 100 samples).

This creates/updates:
- `data/faces_data.pkl`
- `data/names.pkl`

#### 2) Run face recognition + mark attendance
Run:
```bash
python test.py
```

Controls:
- Press **i** to **Punch-in** for the currently detected (recognized) face
- Press **o** to **Punch-out** for the currently detected (recognized) face
- Press **q** to quit

Notes:
- The system performs a **basic liveness (anti-spoof) check** based on short-term motion in the face region. If liveness fails, slightly move/blink and try again.
- If the closest match distance is too high, the face is shown as **Unknown** and attendance won’t be recorded.
- Output CSV format is: `NAME, PUNCH_IN, PUNCH_OUT`

#### 3) View attendance in a browser (optional)
Run:
```bash
streamlit run app.py
```

This displays the selected day’s attendance CSV (if present).

### Hosted demo

The real-time recognition part requires **local webcam access**, so it’s intended to run locally. You *can* host the Streamlit viewer (`app.py`) to display uploaded/generated CSVs, but recognition still must run on a machine with a webcam.

## Complete codebase

All source code for the demo is included in this repository:
- `add_faces.py`: capture face samples for a new user and store them in `data/*.pkl`
- `test.py`: train a classifier from `data/*.pkl`, run live recognition, and write punch-in/out attendance CSVs
- `attendance_utils.py`: CSV read/write helpers for punch-in and punch-out
- `app.py`: Streamlit UI that displays the attendance CSV for a selected date
- `data/haarcascade_frontalface_default.xml`: OpenCV Haar cascade for face detection
- `data/faces_data.pkl`, `data/names.pkl`: serialized training data (generated/updated by `add_faces.py`)
- `Attendance/`: output folder containing daily attendance CSV files
- `requirements.txt`: Python dependencies

## Documentation

### Model and approach used

- **Face detection**: OpenCV **Haar Cascade** (`haarcascade_frontalface_default.xml`) detects face bounding boxes on grayscale frames (with histogram equalization).
- **Face representation**: the detected face region is resized to **50×50** and used as **raw pixel features** (flattened into a vector, normalized to \([0,1]\)).
- **Classifier**: scikit-learn **K-Nearest Neighbors** (`KNeighborsClassifier`) with `n_neighbors=5`.
- **Prediction**: for each detected face, the vector is classified as the closest known label; if the nearest-neighbor distance is too high, it is treated as **Unknown**.

This is a lightweight classical ML baseline (not a deep-learning embedding model).

### Training process

Training is done by data collection + fitting KNN:

1. Run `add_faces.py`
   - Captures face crops for the entered name
   - Applies basic **lighting normalization** (CLAHE) and resizes each crop to **50×50**
   - Appends data to `data/faces_data.pkl` and labels to `data/names.pkl`
2. Run `test.py`
   - Loads `data/faces_data.pkl` and `data/names.pkl`
   - Fits `KNeighborsClassifier` on every run (training is fast because it’s KNN on a small dataset)

### Handling varying lighting conditions (basic)

This repo includes a baseline attempt to improve robustness under lighting changes:
- **Histogram equalization** on the grayscale frame for more stable face detection
- **CLAHE** on the face crop (luminance channel) before feature extraction

This helps with moderate lighting variation, but it is not equivalent to modern face-embedding approaches.

### Basic spoof prevention (liveness)

This repo includes a **basic** liveness gate:
- It measures short-term frame-to-frame change inside the detected face region.
- If there is not enough natural motion, punch-in/out is blocked.

This is **not** strong spoof protection (e.g., it can be bypassed by some replay attacks), but it satisfies the “basic attempt” requirement.

### Accuracy expectations

Because this uses **raw pixels + KNN** (no normalization/augmentation/face alignment/embeddings), accuracy is highly environment-dependent:

- **Best case** (same camera, similar lighting/background, front-facing): recognition can feel “good enough” for a small group.
- **Degrades quickly** with lighting changes, pose changes, distance, blur, or partial occlusion.
- **Not suitable for security** or high-stakes identification; expect occasional false matches, especially as the number of enrolled people grows.

If you need a measurable accuracy number, add a proper train/test split and evaluate on held-out samples per person (this repo currently does not include an evaluation script).

### Known failure cases

- **No/unknown face**: if no face is detected (or the match is **Unknown**), punch-in/out won’t be recorded.
- **Multiple faces**: the system uses the **largest detected face** for recognition and logging.
- **Lighting / shadows**: Haar cascades and raw-pixel KNN are sensitive to lighting changes.
- **Pose / angle**: side profiles and tilted faces often reduce detection/recognition quality.
- **Occlusions**: masks, hands, glasses glare, hats can hurt accuracy.
- **Look-alikes**: similar faces may be confused with raw-pixel features.
- **Low resolution / motion blur**: fast movement or a poor webcam can cause unstable predictions.
- **Dataset growth**: as you enroll more people, KNN may become slower and more error-prone without better features.

## Notes / troubleshooting

- If you get missing file errors for `data/names.pkl` or `data/faces_data.pkl`, run `add_faces.py` first to generate them.
- If voice feedback fails, ensure you’re on Windows and `pywin32` is installed (it’s in `requirements.txt`). Voice is optional; the system still works without it.
- If Streamlit can’t find a CSV, run `python test.py` and record at least one punch-in/out first.