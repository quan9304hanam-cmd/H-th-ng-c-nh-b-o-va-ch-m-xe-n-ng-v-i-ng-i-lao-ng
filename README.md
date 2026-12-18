
# Forklift–Pedestrian Collision Warning System

Repository consolidating the software blocks prepared for the warehouse forklift collision-warning prototype.

## Architecture

1. **Detection / training** – YOLOv8 model trained for `person` and `forklift`.
2. **Tracking** – Ultralytics YOLO tracking with ByteTrack; exports track IDs, bounding boxes, trajectories, annotated video and CSV.
3. **Risk assessment** – separate warning/danger polygons for:
   - Static camera mounted high with a diagonal view.
   - Dynamic camera mounted at the front of the forklift.
   The ground-contact point (bottom-center of the person bounding box) is checked against the zones.
4. **Output** – Python sends `GREEN`, `YELLOW`, `RED`, or `FAULT` over USB serial to ESP32.
5. **Actuation** – ESP32 drives green/yellow/red indicators and buzzer through suitable external driver stages.

## Repository structure

```text
.
├── camera_system/
│   ├── two_cameras.py
│   ├── .env.example
│   └── README.md
├── training/
│   ├── train.py
│   └── data.yaml.example
├── tracking/
│   ├── src/
│   │   ├── main.py
│   │   ├── id_assignment.py
│   │   └── tracking.py
│   ├── models/README.md
│   └── README.md
├── risk_assessment/
│   ├── configs/
│   │   ├── static_camera.json
│   │   └── dynamic_camera.json
│   ├── src/
│   ├── tests/
│   └── README.md
├── esp32_output/
│   ├── esp32/warning_output.ino
│   └── src/
├── requirements.txt
└── .gitignore

# Forklift Collision Warning – ID Assignment and Tracking

This repository section implements:
1. YOLOv8 object detection.
2. ByteTrack multi-object tracking and track ID assignment.
3. Extraction of ID, class, confidence and bounding-box coordinates.
4. Per-ID trajectory history.
5. Export of annotated MP4 video and CSV tracking data.

## Project structure

```text
.
├── models/
│   └── README.md
├── outputs/
│   └── .gitkeep
├── src/
│   ├── id_assignment.py
│   ├── tracking.py
│   └── main.py
├── requirements.txt
├── .gitignore
└── README.md

```

## Setup


```bash
python -m venv .venv
# Windows:
.venv\\Scripts\\activate
# Linux/macOS:
source .venv/bin/activate

pip install -r requirements.txt
```

## Two-camera preview

Configure `FORKLIFT_RTSP_URL` and `STATIC_CAMERA_INDEX` as environment variables; see `camera_system/README.md`. This module captures/displays both feeds but does not yet run inference or risk assessment.

## Train the model

Prepare the combined YOLO dataset using the documented class order:
- class 0: `person`
- class 1: `forklift`

Copy `training/data.yaml.example` to `training/data.yaml`, update its `path`,
then run:

```bash
python training/train.py
```

Or set `DATA_YAML` to the absolute path of your prepared dataset YAML.
The training script uses the previously selected YOLOv8s baseline:
100 epochs, patience 20, batch 16, image size 640. Adjust batch/device for
the available GPU memory.

## Run detection and tracking on a video

Place your trained model at `models/best.pt` (or provide another path):

```bash
python tracking/src/main.py --model models/best.pt --source path/to/video.mp4 --output outputs
```

Example with an RTSP stream:

```bash
python tracking/src/main.py --model models/best.pt --source "rtsp://user:password@camera-ip/stream" --output outputs
```

This tracking runner processes one source at a time. The two-camera risk
assessment module is provided separately; a synchronized dual-camera
capture/processing runner still needs to be integrated and validated with
the actual camera streams.

## Configure risk zones

Edit:
- `risk_assessment/configs/static_camera.json`
- `risk_assessment/configs/dynamic_camera.json`

Each `warning_zone` and `danger_zone` must contain at least 3 normalized
points in the range 0..1. The arrays are intentionally empty until calibrated
from real images for each camera. The example polygon in the module README
is only a format example, not calibrated geometry.

Current model classes are only `person` and `forklift`. The risk module
treats `person` as the hazard class by default and records forklift presence
separately. It cannot detect arbitrary pallets, racks, boxes or obstacles
until those classes are added to the dataset and the model is retrained.

## Risk assessment tests

```bash
pytest risk_assessment/tests
```

These tests cover the risk-level fusion rules; they do not validate camera
calibration, detection quality, real-time timing, or hardware operation.

## ESP32 output

Firmware: `esp32_output/esp32/warning_output.ino`

Python serial sender: `esp32_output/src/esp32_output.py`

Default serial protocol at 115200 baud:
- `GREEN`
- `YELLOW`
- `RED`
- `FAULT`

Change the COM port in the Python sender to the actual ESP32 port. GPIO
assignments and electrical driver stages must match the actual circuit.

## Important integration and safety limitations

- This repository consolidates the separate software blocks; it is not yet
  a fully integrated, validated two-camera application.
- Camera zone polygons are not calibrated.
- The single-camera tracking runner does not synchronize two camera streams.
- The current model has only two classes (`person`, `forklift`).
- Validate timestamp handling using capture timestamps, not processing-end
  timestamps, before relying on stale-frame detection.
- Test with representative warehouse footage and measure false positives,
  false negatives, latency, dropped frames, and ID switches.
- This is a research prototype, not a certified industrial safety system.
  Do not rely on it as the sole means of protecting workers.
- Do not commit private RTSP credentials, datasets, personal videos, or
  large model checkpoints to a public repository.

Python 3.10+ is recommended. Install dependencies:

```bash
pip install -r requirements.txt
```

Put your trained model at `models/best.pt`, or provide another path with `--model`.

## Run on a video

From the repository root:

```bash
python src/main.py --model models/best.pt --source data/test_clip_nearmiss.mp4 --output outputs
```

For CPU inference:

```bash
python src/main.py --model models/best.pt --source data/test_clip_nearmiss.mp4 --device cpu
```

The script creates:
- `outputs/tracked_video.mp4`
- `outputs/tracking_data.csv`

## CSV fields

`frame`, `time_sec`, `track_id`, `class_id`, `class_name`, `confidence`,
`cx`, `cy`, `x1`, `y1`, `x2`, `y2`.

Coordinates are pixel coordinates in the input video. They are not real-world
distances in meters.

## Important notes

- ByteTrack assigns and maintains track IDs across frames. `id_assignment.py`
  extracts and standardizes the IDs returned by Ultralytics.
- `tracking.py` stores recent pixel-coordinate trajectories for each ID.
- IDs are temporary within a tracking session. Occlusion or long disappearance
  can cause an ID switch or a new ID.
- This is a research/prototype component, not a certified safety system.
- Do not commit private videos, credentials, datasets, or large training checkpoints.

