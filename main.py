"""Integrated two-camera forklift/pedestrian collision-warning prototype.

Run from the repository root. Camera URLs and hardware ports are configured
through environment variables; never commit credentials to source control.
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parent
CAMERA_DIR = ROOT / "camera_system"
TRACKING_SRC = ROOT / "tracking" / "src"
RISK_SRC = ROOT / "risk_assessment" / "src"
ESP_SRC = ROOT / "esp32_output" / "src"

for folder in (CAMERA_DIR, TRACKING_SRC, RISK_SRC, ESP_SRC):
    sys.path.insert(0, str(folder))

from two_cameras import (  # noqa: E402
    CameraReader, create_panel, STATIC_CAMERA_INDEX, RTSP_URL,
    PANEL_WIDTH, PANEL_HEIGHT,
)
from id_assignment import extract_object_ids  # noqa: E402
from risk_assessment import TwoCameraRiskAssessment  # noqa: E402
from zone_manager import draw_zone  # noqa: E402


COLORS = {
    "GREEN": (50, 190, 70),
    "YELLOW": (0, 210, 255),
    "RED": (40, 40, 235),
    "FAULT": (180, 70, 210),
}
WINDOW_NAME = "FORKLIFT COLLISION WARNING - INTEGRATED SYSTEM"


def parse_args():
    parser = argparse.ArgumentParser(description="Two-camera forklift collision warning")
    parser.add_argument("--model", default=os.getenv("YOLO_MODEL_PATH", str(ROOT / "models" / "best.pt")))
    parser.add_argument("--static-index", type=int, default=STATIC_CAMERA_INDEX)
    parser.add_argument("--rtsp", default=RTSP_URL, help="Dynamic camera RTSP URL; prefer FORKLIFT_RTSP_URL env var")
    parser.add_argument("--imgsz", type=int, default=int(os.getenv("YOLO_IMGSZ", "416")))
    parser.add_argument("--conf", type=float, default=float(os.getenv("YOLO_CONF", "0.25")))
    parser.add_argument("--infer-every", type=int, default=int(os.getenv("INFER_EVERY_N_FRAMES", "2")))
    parser.add_argument("--device", default=os.getenv("YOLO_DEVICE", "cpu"))
    parser.add_argument("--max-frame-age", type=float, default=1.5)
    parser.add_argument("--serial-port", default=os.getenv("ESP32_COM_PORT", ""), help="Optional ESP32 COM port, e.g. COM5")
    parser.add_argument("--no-display", action="store_true", help="Run without OpenCV window")
    return parser.parse_args()


def draw_detections(frame, objects):
    out = frame.copy()
    for obj in objects:
        name = str(obj.get("class_name", "object")).upper()
        color = (255, 150, 0) if name == "PERSON" else (0, 220, 100)
        x1, y1 = int(obj["x1"]), int(obj["y1"])
        x2, y2 = int(obj["x2"]), int(obj["y2"])
        tid = obj.get("track_id", "-")
        conf = float(obj.get("confidence", 0.0))
        cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
        cv2.putText(out, f"{name} ID:{tid} {conf:.2f}",
                    (x1, max(20, y1 - 8)), cv2.FONT_HERSHEY_SIMPLEX,
                    0.55, color, 2)
        cv2.circle(out, ((x1 + x2) // 2, y2), 5, (255, 255, 255), -1)
    return out


def build_dashboard(overall, static_result, dynamic_result, esp_enabled):
    width = PANEL_WIDTH * 2
    panel = np.zeros((190, width, 3), dtype=np.uint8)
    level = overall["level"]
    cv2.rectangle(panel, (15, 15), (275, 100), COLORS[level], -1)
    cv2.putText(panel, level, (35, 75), cv2.FONT_HERSHEY_DUPLEX, 1.5, (255, 255, 255), 3)

    for i, (label, result) in enumerate((("STATIC", static_result), ("DYNAMIC", dynamic_result))):
        y = 42 + i * 42
        state = result["level"]
        cv2.putText(panel, f"{label}: {state}", (310, y), cv2.FONT_HERSHEY_SIMPLEX,
                    0.68, COLORS[state], 2)
    cv2.putText(panel, "YOLOv8 + ByteTrack | CPU/GPU | Two-camera risk fusion",
                (310, 125), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (220, 220, 220), 1)

    for i, state in enumerate(("GREEN", "YELLOW", "RED")):
        active = level == state or (level == "FAULT" and state == "RED")
        cv2.circle(panel, (920 + i * 75, 55), 22,
                   COLORS[state] if active else (55, 55, 55), -1)
    cv2.putText(panel, f"ESP32: {'CONNECTED' if esp_enabled else 'DISABLED'}",
                (900, 125), cv2.FONT_HERSHEY_SIMPLEX, 0.48,
                (80, 220, 100) if esp_enabled else (180, 180, 180), 1)
    reasons = overall.get("reasons", [])
    summary = "; ".join(reasons) if reasons else "No hazard detected in configured zones"
    cv2.putText(panel, summary[:145], (15, 155), cv2.FONT_HERSHEY_SIMPLEX,
                0.43, (225, 225, 225), 1)
    cv2.putText(panel, "Q/ESC: quit", (1100, 175), cv2.FONT_HERSHEY_SIMPLEX,
                0.42, (180, 180, 180), 1)
    return panel


def main():
    args = parse_args()
    model_path = Path(args.model)
    if not model_path.is_file():
        raise FileNotFoundError(
            f"Cannot find YOLO model: {model_path}\n"
            "Place best.pt in models/best.pt or pass --model PATH."
        )
    if not args.rtsp:
        raise RuntimeError("Dynamic camera RTSP URL is missing. Set FORKLIFT_RTSP_URL.")
    if args.infer_every < 1:
        raise ValueError("--infer-every must be >= 1")

    config_dir = ROOT / "risk_assessment" / "configs"
    risk_engine = TwoCameraRiskAssessment(
        config_dir=config_dir,
        class_names={0: "person", 1: "forklift"},
        max_frame_age_s=args.max_frame_age,
    )

    print("=" * 64)
    print(" FORKLIFT–PEDESTRIAN COLLISION WARNING SYSTEM")
    print("=" * 64)
    print(f"[MODEL] {model_path}")
    print(f"[DEVICE] {args.device}; imgsz={args.imgsz}; conf={args.conf}")
    print("[CAMERA] Static: laptop/webcam; Dynamic: forklift-front RTSP")
    print("[RISK] Independent zones loaded from risk_assessment/configs")

    print("[MODEL] Loading independent YOLO trackers...")
    model_static = YOLO(str(model_path))
    model_dynamic = YOLO(str(model_path))
    print("[MODEL] Classes:", model_static.names)

    esp_output = None
    if args.serial_port:
        try:
            from esp32_output import ESP32WarningOutput
            esp_output = ESP32WarningOutput(port=args.serial_port, baudrate=115200)
            print(f"[ESP32] Serial connected: {args.serial_port}")
        except Exception as exc:
            print(f"[ESP32] Could not connect ({exc}); continuing with visual output only")

    static_cam = CameraReader(args.static_index, "Static Camera", is_network=False)
    dynamic_cam = CameraReader(args.rtsp, "Dynamic Camera", is_network=True)

    static_objects, dynamic_objects = [], []
    static_frame_for_risk = dynamic_frame_for_risk = None
    static_ts_for_risk = dynamic_ts_for_risk = None
    static_result = {"camera": "static", "level": "FAULT", "reasons": ["Waiting for static camera"]}
    dynamic_result = {"camera": "dynamic", "level": "FAULT", "reasons": ["Waiting for dynamic camera"]}
    overall = {"level": "FAULT", "reasons": ["Waiting for camera streams"]}
    frame_counts = {"static": 0, "dynamic": 0}
    previous_sent_state = None

    if not args.no_display:
        cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(WINDOW_NAME, PANEL_WIDTH * 2, PANEL_HEIGHT + 190)

    print("[RUNNING] Press Q or ESC to stop.")
    try:
        while True:
            frame_s, connected_s, ts_s = static_cam.read()
            frame_d, connected_d, ts_d = dynamic_cam.read()

            if frame_s is not None and connected_s:
                frame_counts["static"] += 1
                if frame_counts["static"] % args.infer_every == 0:
                    try:
                        result_s = model_static.track(
                            source=frame_s, persist=True, tracker="bytetrack.yaml",
                            imgsz=args.imgsz, conf=args.conf, device=args.device,
                            verbose=False,
                        )[0]
                        static_objects = extract_object_ids(result_s, model_static.names)
                        static_frame_for_risk, static_ts_for_risk = frame_s.copy(), ts_s
                    except Exception as exc:
                        static_frame_for_risk, static_ts_for_risk = None, None
                        static_result = {"camera": "static", "level": "FAULT",
                                         "reasons": [f"Static AI inference error: {exc}"]}
            else:
                static_objects = []
                static_frame_for_risk, static_ts_for_risk = None, None
                static_result = {"camera": "static", "level": "FAULT", "reasons": ["Static camera disconnected"]}

            if frame_d is not None and connected_d:
                frame_counts["dynamic"] += 1
                if frame_counts["dynamic"] % args.infer_every == 0:
                    try:
                        result_d = model_dynamic.track(
                            source=frame_d, persist=True, tracker="bytetrack.yaml",
                            imgsz=args.imgsz, conf=args.conf, device=args.device,
                            verbose=False,
                        )[0]
                        dynamic_objects = extract_object_ids(result_d, model_dynamic.names)
                        dynamic_frame_for_risk, dynamic_ts_for_risk = frame_d.copy(), ts_d
                    except Exception as exc:
                        dynamic_frame_for_risk, dynamic_ts_for_risk = None, None
                        dynamic_result = {"camera": "dynamic", "level": "FAULT",
                                          "reasons": [f"Dynamic AI inference error: {exc}"]}
            else:
                dynamic_objects = []
                dynamic_frame_for_risk, dynamic_ts_for_risk = None, None
                dynamic_result = {"camera": "dynamic", "level": "FAULT", "reasons": ["Dynamic camera disconnected"]}

            # Evaluate only when the latest inference frames from both cameras exist.
            if static_frame_for_risk is not None and dynamic_frame_for_risk is not None:
                overall = risk_engine.evaluate(
                    static_objects, static_frame_for_risk,
                    dynamic_objects, dynamic_frame_for_risk,
                    static_timestamp=static_ts_for_risk,
                    dynamic_timestamp=dynamic_ts_for_risk,
                )
                static_result, dynamic_result = overall["static"], overall["dynamic"]
            else:
                overall = {
                    "level": "FAULT",
                    "reasons": static_result.get("reasons", []) + dynamic_result.get("reasons", []),
                }

            if esp_output is not None and overall["level"] != previous_sent_state:
                try:
                    esp_output.send_state(overall["level"])
                    previous_sent_state = overall["level"]
                except Exception as exc:
                    print(f"[ESP32] Send error: {exc}")
                    try:
                        esp_output.close()
                    except Exception:
                        pass
                    esp_output = None

            if not args.no_display:
                if frame_s is not None:
                    annotated_s = draw_detections(frame_s, static_objects)
                    cfg = risk_engine.configs["static"]
                    draw_zone(annotated_s, cfg.get("warning_zone", []), (0, 200, 255), "WARNING")
                    draw_zone(annotated_s, cfg.get("danger_zone", []), (0, 0, 255), "DANGER")
                else:
                    annotated_s = None
                if frame_d is not None:
                    annotated_d = draw_detections(frame_d, dynamic_objects)
                    cfg = risk_engine.configs["dynamic"]
                    draw_zone(annotated_d, cfg.get("warning_zone", []), (0, 200, 255), "WARNING")
                    draw_zone(annotated_d, cfg.get("danger_zone", []), (0, 0, 255), "DANGER")
                else:
                    annotated_d = None
                left = create_panel(annotated_s, "CAMERA 01 - STATIC / DIAGONAL", connected_s)
                right = create_panel(annotated_d, "CAMERA 02 - DYNAMIC / FORKLIFT", connected_d)
                dashboard = build_dashboard(overall, static_result, dynamic_result, esp_output is not None)
                cv2.imshow(WINDOW_NAME, np.vstack((np.hstack((left, right)), dashboard)))
                if (cv2.waitKey(1) & 0xFF) in (ord("q"), 27):
                    break

    except KeyboardInterrupt:
        print("\n[STOP] Keyboard interrupt")
    except Exception as exc:
        print(f"[ERROR] {type(exc).__name__}: {exc}")
        if esp_output is not None:
            try:
                esp_output.send_state("FAULT", force=True)
            except Exception:
                pass
        raise
    finally:
        if esp_output is not None:
            try:
                esp_output.send_state("FAULT", force=True)
                esp_output.close()
            except Exception as exc:
                print(f"[ESP32] Cleanup warning: {exc}")
        static_cam.stop()
        dynamic_cam.stop()
        if not args.no_display:
            cv2.destroyAllWindows()
        print("[STOP] Camera threads and outputs closed")


if __name__ == "__main__":
    main()
