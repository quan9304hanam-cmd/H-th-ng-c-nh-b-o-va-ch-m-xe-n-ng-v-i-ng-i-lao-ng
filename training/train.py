"""Train YOLOv8s for person/forklift detection.

Run in Colab or a Python environment with Ultralytics installed.
Update DATA_YAML and output paths for your environment.
"""
import os
from pathlib import Path
from ultralytics import YOLO

# Disable optional experiment-tracking integrations that previously caused
# initialization problems in the Colab environment.
os.environ.setdefault("WANDB_DISABLED", "true")

DATA_YAML = os.getenv("DATA_YAML", "dataset/data.yaml")
MODEL = os.getenv("BASE_MODEL", "yolov8s.pt")
PROJECT = os.getenv("TRAIN_PROJECT", "runs/forklift_training")
NAME = os.getenv("TRAIN_NAME", "forklift_safety_yolov8s")

if not Path(DATA_YAML).is_file():
    raise FileNotFoundError(
        f"Cannot find dataset YAML: {DATA_YAML}. "
        "Set DATA_YAML to the path of YOLO_Combined_v1/data.yaml."
    )

model = YOLO(MODEL)
model.train(
    data=DATA_YAML,
    epochs=100,
    patience=20,
    batch=16,
    imgsz=640,
    save=True,
    save_period=10,
    cache=False,
    device=0,
    workers=2,
    project=PROJECT,
    name=NAME,
    pretrained=True,
    optimizer="auto",
    verbose=True,
    seed=42,
    deterministic=True,
    single_cls=False,
    close_mosaic=10,
    resume=False,
    amp=True,
    val=True,
    split="val",
    iou=0.7,
    max_det=300,
    plots=True,
)
