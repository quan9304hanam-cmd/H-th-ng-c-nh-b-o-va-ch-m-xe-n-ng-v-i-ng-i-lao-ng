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
