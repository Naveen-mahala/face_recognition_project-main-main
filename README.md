# Face Recognition Attendance (OpenCV + KNN)

This project captures face samples from a webcam, trains a simple classifier, recognizes faces in real time, and writes attendance logs to daily CSV files.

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
- The script captures **100** face samples (50×50) from your webcam.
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
- Press **o** to **write attendance** for the currently detected face into `Attendance/Attendance_DD-MM-YYYY.csv`
- Press **q** to quit

#### 3) View attendance in a browser (optional)
Run:
```bash
streamlit run app.py
```

This displays the current day’s attendance CSV (if present).

### Hosted demo

The real-time recognition part requires **local webcam access**, so it’s intended to run locally. You *can* host the Streamlit viewer (`app.py`) to display uploaded/generated CSVs, but recognition still must run on a machine with a webcam.

## Complete codebase

All source code for the demo is included in this repository:
- `add_faces.py`: capture face samples for a new user and store them in `data/*.pkl`
- `test.py`: train a classifier from `data/*.pkl`, run live recognition, and write attendance CSVs
- `app.py`: Streamlit UI that displays the attendance CSV for the current date
- `data/haarcascade_frontalface_default.xml`: OpenCV Haar cascade for face detection
- `data/faces_data.pkl`, `data/names.pkl`: serialized training data (generated/updated by `add_faces.py`)
- `Attendance/`: output folder containing daily attendance CSV files
- `requirements.txt`: Python dependencies

## Documentation

### Model and approach used

- **Face detection**: OpenCV **Haar Cascade** (`haarcascade_frontalface_default.xml`) detects face bounding boxes on grayscale frames.
- **Face representation**: the detected face region is resized to **50×50** and used as **raw pixel features** (flattened into a vector).
- **Classifier**: scikit-learn **K-Nearest Neighbors** (`KNeighborsClassifier`) with `n_neighbors=5`.
- **Prediction**: for each detected face, the resized-and-flattened vector is classified as the closest known label.

This is a lightweight classical ML baseline (not a deep-learning embedding model).

### Training process

Training is done by data collection + fitting KNN:

1. Run `add_faces.py`
   - Captures **100** face crops for the entered name
   - Resizes each crop to **50×50**
   - Appends data to `data/faces_data.pkl` and labels to `data/names.pkl`
2. Run `test.py`
   - Loads `data/faces_data.pkl` and `data/names.pkl`
   - Fits `KNeighborsClassifier` on every run (training is fast because it’s KNN on a small dataset)

### Accuracy expectations

Because this uses **raw pixels + KNN** (no normalization/augmentation/face alignment/embeddings), accuracy is highly environment-dependent:

- **Best case** (same camera, similar lighting/background, front-facing): recognition can feel “good enough” for a small group.
- **Degrades quickly** with lighting changes, pose changes, distance, blur, or partial occlusion.
- **Not suitable for security** or high-stakes identification; expect occasional false matches, especially as the number of enrolled people grows.

If you need a measurable accuracy number, add a proper train/test split and evaluate on held-out samples per person (this repo currently does not include an evaluation script).

### Known failure cases

- **No face detected**: pressing **o** before any face is detected can error or log stale data (because `attendance` is created only after a detection).
- **Multiple faces**: the current loop effectively keeps the **last processed face** as the one logged when you press **o**.
- **Lighting / shadows**: Haar cascades and raw-pixel KNN are sensitive to lighting changes.
- **Pose / angle**: side profiles and tilted faces often reduce detection/recognition quality.
- **Occlusions**: masks, hands, glasses glare, hats can hurt accuracy.
- **Look-alikes**: similar faces may be confused with raw-pixel features.
- **Low resolution / motion blur**: fast movement or a poor webcam can cause unstable predictions.
- **Dataset growth**: as you enroll more people, KNN may become slower and more error-prone without better features.

## Notes / troubleshooting

- If you get missing file errors for `data/names.pkl` or `data/faces_data.pkl`, run `add_faces.py` first to generate them.
- If voice feedback fails, ensure you’re on Windows and `pywin32` installed (it’s in `requirements.txt`)...