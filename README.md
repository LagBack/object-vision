# Object Vision Pro

A production-grade desktop application for real-time object detection,
tracking, OCR, and ROI-based analysis from a live webcam feed — built with
PySide6, OpenCV, and Ultralytics YOLO.

---

## 1. Project Architecture

The codebase is split into clean, independent layers so each concern can be
modified, tested, or replaced without touching the others.

```
object_vision_pro/
├── main.py                      # Application entry point
├── requirements.txt
├── config/
│   ├── settings.py              # AppSettings dataclass + persistence (JSON)
│   └── user_config.json         # Auto-generated on first save (gitignored)
├── core/                        # Pure logic, no Qt imports here
│   ├── detector.py               # DetectionEngine: YOLO load/infer/track
│   ├── ocr_engine.py              # OCREngine: lazy EasyOCR wrapper
│   ├── roi_manager.py             # ROIZone / ROIManager
│   ├── renderer.py                # Drawing: boxes, labels, ROI, OCR overlays
│   └── video_stream.py            # cv2.VideoCapture wrapper
├── workers/
│   └── detection_worker.py        # QThread pipeline: capture→infer→emit
├── data/
│   ├── models.py                   # LogEntry / SessionStats dataclasses
│   └── logger.py                    # DetectionLogger (+ JSON export)
├── ui/
│   ├── theme.py                      # Dark QSS stylesheet
│   ├── main_window.py                 # Application shell
│   └── widgets/
│       ├── video_widget.py             # Live preview + ROI drawing
│       ├── stats_panel.py              # FPS / totals / runtime tiles
│       ├── log_panel.py                # Scrolling detection table + export
│       ├── ocr_panel.py                # Recognized text list
│       └── settings_panel.py           # All live-tunable controls
├── utils/
│   ├── helpers.py                       # FPSCounter, camera probing, etc.
│   └── logging_config.py                 # Rotating file + console logging
├── logs/                                  # App logs (gitignored)
└── snapshots/                             # Saved snapshots + metadata
```

### Data flow

```
VideoStream → DetectionWorker (QThread)
                 ├─ DetectionEngine.infer()   → YOLO detect/track
                 ├─ ROIManager filter
                 ├─ OCREngine.read() (every N frames)
                 ├─ renderer.draw_*()         → annotated frame
                 ├─ DetectionLogger.log()     → session log + stats
                 └─ Qt signals → MainWindow (UI thread)
```

Everything that touches the camera or the model runs on a background
`QThread`; the UI thread only ever receives already-rendered `QImage`
frames and small stat dictionaries via signals, which is what keeps the
interface fluid even at 30+ FPS.

---

## 2. Major Design Decisions

**Ultralytics' built-in tracker instead of a hand-rolled one.**
`model.track(..., persist=True, tracker="bytetrack.yaml")` gives
production-quality ByteTrack/BoT-SORT tracking — persistent IDs, motion
prediction, re-identification after brief occlusion — with one call.
Re-implementing this from scratch would produce a strictly worse tracker
for no real benefit, so the engine simply exposes a clean `Detection`
dataclass on top of it (and switches back to plain `predict()` when
tracking is disabled).

**Worker as a `QObject` moved to a `QThread`, not a `QThread` subclass.**
This is the canonical Qt threading pattern: it keeps the worker's signal
connections fully queued and thread-safe and makes start/stop lifecycle
management (quit/wait) predictable, avoiding the classic "GUI freezes"
bug that plagues most webcam-in-Qt tutorials.

**Frame-skip instead of dropping frames blindly.**
Rather than throttling capture FPS, the worker keeps grabbing frames at
camera speed (for a smooth preview) but only runs YOLO inference every
`1 + frame_skip` frames, redrawing the last known detections in between.
This keeps the *preview* silky on integrated GPUs while keeping the
*inference* cost bounded — a far better trade-off for laptops than
uniformly lowering capture FPS.

**EasyOCR over Tesseract.**
EasyOCR ships its own deep-learning detector + recognizer, runs on CUDA
when available, and needs no separate system-level binary on Windows
(no PATH configuration, no `pytesseract` + Tesseract-OCR installer
dance). It's loaded lazily in a background-safe way so enabling OCR
never blocks the UI or the detection loop while its models warm up.

**ROI as a drawn rectangle filtered on detection centers.**
Simpler and faster than masking the frame before inference (which would
also break YOLO's expectation of full-frame context for accurate boxes
near zone edges). Filtering by box center after detection is cheap,
correct for the stated "detect only inside selected zones" requirement,
and trivially supports multiple zones.

**Model switching without restart.**
`DetectionEngine.load_model()` is idempotent and thread-safe behind a
lock; the Settings panel just updates `AppSettings.model_key`, and the
worker (or `MainWindow._on_model_changed` if already running) calls
`load_model()` again with the new path. Ultralytics auto-downloads
weights on first use, so switching to a never-before-used model size
simply triggers a one-time download.

**Single source of truth for settings.**
`AppSettings` is a plain dataclass instance shared by reference between
the Settings panel, the worker, and the engine. Any toggle in the UI is
visible to the running detection loop on the very next frame — no event
bus, no restart, no desync.

---

## 3. Performance Optimization Notes

- **Device auto-detection**: `DetectionEngine` resolves `"auto"` to
  `cuda:0` when a CUDA-capable GPU is present, otherwise `cpu`. FP16
  (`half_precision`) is only ever applied on CUDA, since it's a no-op or
  a regression on CPU/iGPU.
- **YOLOv8n by default**: the nano model is the right default for
  integrated GPUs and most laptops; v8s/v8m are offered for users with
  discrete NVIDIA GPUs who want higher accuracy at the cost of FPS.
- **Frame skip** is exposed directly in Settings for users on weaker
  hardware — set it to 1–3 to roughly halve/quarter inference load while
  keeping a smooth preview.
- **Minimal capture buffering** (`CAP_PROP_BUFFERSIZE = 1`,
  `cv2.CAP_DSHOW` backend on Windows) avoids the multi-frame latency
  buildup common with default OpenCV camera settings.
- **OCR runs at a much lower cadence** (`ocr_every_n_frames`, default
  10) since text recognition is comparatively expensive and rarely
  needs frame-by-frame freshness.
- **Rolling-window FPS counter** (last 30 timestamps) gives a stable,
  representative reading instead of a jittery instant-frame-time number.
- **Export/ONNX/TensorRT path**: Ultralytics models can be exported via
  `model.export(format="onnx")` or `format="engine"` (TensorRT) for
  further speedup on NVIDIA hardware. This app loads `.pt` weights by
  default for simplicity/portability; advanced users can point
  `AVAILABLE_MODELS` in `config/settings.py` at an exported `.onnx` or
  `.engine` file path — `YOLO(path)` transparently accepts either.

---

## 4. Installation (Windows 11, Python 3.12)

```powershell
# 1. Create and activate a virtual environment
python -m venv .venv
.venv\Scripts\activate

# 2. Install PyTorch FIRST, matching your hardware.
# For an NVIDIA RTX GPU (CUDA 12.1 build):
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu121

# For CPU-only / integrated GPU (no NVIDIA CUDA GPU):
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu

# 3. Install the rest of the dependencies
pip install -r requirements.txt
```

> **Why install PyTorch separately?** `pip install ultralytics` alone
> will pull in a CPU-only PyTorch by default, which silently disables
> GPU acceleration. Installing the matching CUDA build first ensures
> `torch.cuda.is_available()` returns `True` on RTX hardware.

The first time you run the app, Ultralytics will automatically download
the selected model's weights (`yolov8n.pt`, etc.) to its cache directory.
The first time OCR is enabled, EasyOCR will similarly download its
recognition models.

---

## 5. Run Instructions

```powershell
python main.py
```

1. Choose your webcam from the **Camera** dropdown in the top bar.
2. Click **▶ Start Detection**.
3. Switch tabs on the right to view **Stats**, the **Log**, **OCR**
   results, or to change **Settings** (model, confidence, tracker, ROI,
   OCR, overlay options) — all changes apply live, no restart needed.
4. To restrict detection to specific areas: open **Settings → Region of
   Interest**, click **Draw ROI Zone**, then drag a rectangle on the
   video preview. Enable **Enable ROI filtering** to activate it.
5. Click **📷 Snapshot** at any time to save the current annotated frame
   (PNG) plus a JSON metadata sidecar to `snapshots/`.
6. In the **Log** tab, click **Export JSON** to save the full session's
   detection log (timestamp, object, confidence, track ID) to a file of
   your choosing.

---

## 6. Notes on Scope / Extensibility

- License-plate **recognition** (not lookup) is provided through the
  general OCR pipeline — any plate visible to the camera is read as
  text alongside signs, labels, and packaging, per the stated
  requirement that this is recognition-only.
- Swapping in a different model file (custom-trained `.pt`, exported
  `.onnx`, or TensorRT `.engine`) only requires adding an entry to
  `AVAILABLE_MODELS` in `config/settings.py` — the rest of the
  application is model-agnostic.
- All thresholds, intervals, and toggles described above live in
  `config/settings.py` as a single `AppSettings` dataclass, making the
  whole app's behavior auditable and configurable from one file.
