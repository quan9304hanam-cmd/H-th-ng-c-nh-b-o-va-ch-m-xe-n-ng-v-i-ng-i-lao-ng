"""Run YOLOv8 + ByteTrack, export annotated video and tracking CSV."""

import argparse
import csv
from pathlib import Path

import cv2
from ultralytics import YOLO

from id_assignment import extract_object_ids
from tracking import ObjectTracker


CSV_FIELDS = [
    "frame", "time_sec", "track_id", "class_id", "class_name",
    "confidence", "cx", "cy", "x1", "y1", "x2", "y2"
]


def parse_args():
    parser = argparse.ArgumentParser(
        description="Forklift/person detection and ByteTrack tracking"
    )
    parser.add_argument("--model", required=True, help="Path to trained best.pt")
    parser.add_argument("--source", required=True, help="Video path, camera index, or stream URL")
    parser.add_argument("--output", default="outputs", help="Output directory")
    parser.add_argument("--tracker", default="bytetrack.yaml", help="Ultralytics tracker config")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--iou", type=float, default=0.7)
    parser.add_argument("--device", default="0", help="GPU index, or cpu")
    parser.add_argument("--max-history", type=int, default=50)
    return parser.parse_args()


def main():
    args = parse_args()

    model_path = Path(args.model)
    if not model_path.is_file():
        raise FileNotFoundError(f"Model file not found: {model_path}")

    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    video_path = output_dir / "tracked_video.mp4"
    csv_path = output_dir / "tracking_data.csv"

    model = YOLO(str(model_path))
    object_tracker = ObjectTracker(max_history=args.max_history)

    # Open the source once to obtain video properties.
    cap = cv2.VideoCapture(args.source)
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video/source: {args.source}")

    fps = cap.get(cv2.CAP_PROP_FPS)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()

    if fps <= 0:
        fps = 24.0
    if width <= 0 or height <= 0:
        raise RuntimeError(
            "Could not read source dimensions. This script currently expects a video source."
        )

    writer = cv2.VideoWriter(
        str(video_path),
        cv2.VideoWriter_fourcc(*"mp4v"),
        fps,
        (width, height)
    )
    if not writer.isOpened():
        raise RuntimeError(f"Cannot create output video: {video_path}")

    frame_number = 0
    try:
        with csv_path.open("w", newline="", encoding="utf-8") as csv_file:
            csv_writer = csv.DictWriter(csv_file, fieldnames=CSV_FIELDS)
            csv_writer.writeheader()

            results = model.track(
                source=args.source,
                tracker=args.tracker,
                imgsz=args.imgsz,
                conf=args.conf,
                iou=args.iou,
                persist=True,
                stream=True,
                save=False,
                device=args.device,
                verbose=False
            )

            for result in results:
                frame_number += 1
                timestamp_sec = (frame_number - 1) / fps

                objects = extract_object_ids(result, model.names)
                object_tracker.update(objects, frame_number, timestamp_sec)

                # result.plot() draws boxes, class names and track IDs.
                frame = result.plot()
                frame = object_tracker.draw_trajectories(frame)

                for obj in objects:
                    csv_writer.writerow({
                        "frame": frame_number,
                        "time_sec": round(timestamp_sec, 4),
                        **obj
                    })

                writer.write(frame)

                if frame_number % 50 == 0:
                    print(f"Processed {frame_number} frames")

    finally:
        writer.release()

    print("\nFinished.")
    print(f"Frames processed: {frame_number}")
    print(f"Video: {video_path.resolve()}")
    print(f"CSV:   {csv_path.resolve()}")
    print(f"Unique track IDs seen: {len(object_tracker.trajectories)}")


if __name__ == "__main__":
    main()
