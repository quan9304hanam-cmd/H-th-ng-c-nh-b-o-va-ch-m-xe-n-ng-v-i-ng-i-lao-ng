"""
Forklift collision-warning simulation - revised integration.

Uses the user's original camera_system/two_cameras.py unchanged.
- Static camera: zone-based pedestrian warning.
- Dynamic camera: any detected person in the forward camera view => YELLOW;
  person inside dynamic danger polygon => RED.
- Separate polygon geometry for each camera.
- Displays detection boxes, IDs, class counts and per-camera risk.

Run from C:\\DATN in VS Code PowerShell:
    .\\.venv\\Scripts\\Activate.ps1
    python main.py

Keys: Q/ESC quit, D toggle demo zones.
IMPORTANT: The default polygons are illustrative, NOT calibrated safety zones.
This is a research simulation, not a certified industrial safety system.
"""

import os
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

PROJECT_DIR = Path(__file__).resolve().parent
CAMERA_DIR = PROJECT_DIR / "camera_system"
MODEL_PATH = Path(os.getenv("YOLO_MODEL_PATH", str(PROJECT_DIR / "models" / "best.pt")))
STATIC_CAMERA_INDEX = int(os.getenv("STATIC_CAMERA_INDEX", "0"))

IMGSZ = int(os.getenv("YOLO_IMGSZ", "416"))
CONFIDENCE = float(os.getenv("YOLO_CONF", "0.20"))
INFER_EVERY_N_FRAMES = max(1, int(os.getenv("INFER_EVERY_N_FRAMES", "3")))
STALE_AFTER_SECONDS = 8.0
ZONES_ENABLED = True

# Demo polygons use normalized coordinates (0..1).
# Static camera: broad warehouse intersection area, viewed from above/diagonal.
STATIC_WARNING = [
    (0.12, 0.35), (0.88, 0.35), (0.98, 0.96), (0.02, 0.96)
]
STATIC_DANGER = [
    (0.34, 0.55), (0.66, 0.55), (0.78, 0.96), (0.22, 0.96)
]

# Dynamic camera: forward-facing corridor. Deliberately different geometry.
DYNAMIC_WARNING = [
    (0.28, 0.18), (0.72, 0.18), (0.98, 0.98), (0.02, 0.98)
]
DYNAMIC_DANGER = [
    (0.39, 0.42), (0.61, 0.42), (0.82, 0.98), (0.18, 0.98)
]

COLORS = {
    "GREEN": (50, 190, 70),
    "YELLOW": (0, 210, 255),
    "RED": (40, 40, 235),
    "FAULT": (180, 70, 210),
}
WINDOW_NAME = "FORKLIFT COLLISION WARNING - FULL SYSTEM"


if not (CAMERA_DIR / "two_cameras.py").is_file():
    raise FileNotFoundError(
        "Missing camera_system/two_cameras.py. "
        "Keep your original camera file at C:\\DATN\\camera_system\\two_cameras.py"
    )

sys.path.insert(0, str(CAMERA_DIR))
import two_cameras as camera_module

# Use camera settings defined in the original camera module. Do not duplicate RTSP URL.
STATIC_CAMERA_INDEX = camera_module.LAPTOP_CAMERA_INDEX


def get_class_ids(model):
    names = model.names
    if isinstance(names, list):
        names = {i: name for i, name in enumerate(names)}

    normalized = {
        int(i): str(name).strip().lower().replace("_", " ").replace("-", " ")
        for i, name in names.items()
    }
    person_ids = {
        i for i, name in normalized.items()
        if name in {"person", "pedestrian", "worker", "human"}
    }
    forklift_ids = {
        i for i, name in normalized.items()
        if "forklift" in name or "fork lift" in name
    }

    # Fallback for the project's combined dataset mapping.
    if not person_ids and 0 in normalized:
        person_ids = {0}
    if not forklift_ids and 1 in normalized:
        forklift_ids = {1}

    print(f"[MODEL] names={normalized}")
    print(f"[MODEL] person IDs={sorted(person_ids)}, forklift IDs={sorted(forklift_ids)}")
    if not person_ids:
        raise RuntimeError(
            "Model does not expose a person class. Check best.pt and its class names."
        )
    return person_ids, forklift_ids


def track_objects(model, frame, person_ids, forklift_ids):
    result = model.track(
        source=frame,
        persist=True,
        tracker="bytetrack.yaml",
        conf=CONFIDENCE,
        imgsz=IMGSZ,
        device="cpu",
        verbose=False,
    )[0]

    objects = []
    boxes = result.boxes
    if boxes is None or len(boxes) == 0:
        return objects

    coords = boxes.xyxy.cpu().numpy()
    class_ids = boxes.cls.cpu().numpy().astype(int)
    confidences = boxes.conf.cpu().numpy()
    ids = (
        boxes.id.cpu().numpy().astype(int)
        if boxes.id is not None else np.full(len(coords), -1, dtype=int)
    )

    for box, cls_id, conf, track_id in zip(coords, class_ids, confidences, ids):
        x1, y1, x2, y2 = map(int, box)
        objects.append({
            "x1": x1, "y1": y1, "x2": x2, "y2": y2,
            "cx": (x1 + x2) // 2, "foot_y": y2,
            "class_id": int(cls_id), "track_id": int(track_id),
            "confidence": float(conf),
            "person": int(cls_id) in person_ids,
            "forklift": int(cls_id) in forklift_ids,
        })
    return objects


def polygon_pixels(points, width, height):
    return np.array(
        [(int(x * width), int(y * height)) for x, y in points],
        dtype=np.int32,
    )


def inside(point, polygon):
    return cv2.pointPolygonTest(polygon, point, False) >= 0


def assess_static(objects, frame_shape):
    """Static view: warn only when pedestrian enters mapped intersection zones."""
    if not ZONES_ENABLED:
        return "FAULT", ["Demo zones disabled"]

    h, w = frame_shape[:2]
    warning = polygon_pixels(STATIC_WARNING, w, h)
    danger = polygon_pixels(STATIC_DANGER, w, h)
    state, reasons = "GREEN", []

    for obj in objects:
        if not obj["person"]:
            continue
        foot = (obj["cx"], obj["foot_y"])
        if inside(foot, danger):
            state = "RED"
            reasons.append(f'Person ID {obj["track_id"]} in static danger zone')
        elif inside(foot, warning) and state != "RED":
            state = "YELLOW"
            reasons.append(f'Person ID {obj["track_id"]} in static warning zone')
    return state, reasons


def assess_dynamic(objects, frame_shape):
    """
    Forward camera policy:
    - Any detected person in this camera view => at least YELLOW.
    - Person inside the closer danger polygon => RED.
    This avoids GREEN when a pedestrian is visibly detected by the forklift camera.
    """
    if not ZONES_ENABLED:
        return "FAULT", ["Demo zones disabled"]

    h, w = frame_shape[:2]
    danger = polygon_pixels(DYNAMIC_DANGER, w, h)
    people = [obj for obj in objects if obj["person"]]

    if not people:
        return "GREEN", []

    state, reasons = "YELLOW", []
    for obj in people:
        foot = (obj["cx"], obj["foot_y"])
        if inside(foot, danger):
            state = "RED"
            reasons.append(f'Person ID {obj["track_id"]} in dynamic danger zone')
        else:
            reasons.append(
                f'Person ID {obj["track_id"]} detected in forklift camera view'
            )
    return state, reasons


def fuse(static_state, dynamic_state, static_ok, dynamic_ok):
    # Emergency red takes priority; otherwise unavailable camera => FAULT.
    if static_state == "RED" or dynamic_state == "RED":
        return "RED"
    if not static_ok or not dynamic_ok:
        return "FAULT"
    if static_state == "FAULT" or dynamic_state == "FAULT":
        return "FAULT"
    if static_state == "YELLOW" or dynamic_state == "YELLOW":
        return "YELLOW"
    return "GREEN"


def draw_camera(frame, objects, warning_points, danger_points, title, is_dynamic=False):
    out = frame.copy()
    h, w = out.shape[:2]

    if ZONES_ENABLED:
        warn_poly = polygon_pixels(warning_points, w, h)
        danger_poly = polygon_pixels(danger_points, w, h)
        overlay = out.copy()
        cv2.fillPoly(overlay, [warn_poly], (0, 190, 255))
        cv2.fillPoly(overlay, [danger_poly], (0, 0, 255))
        out = cv2.addWeighted(overlay, 0.12, out, 0.88, 0)
        cv2.polylines(out, [warn_poly], True, (0, 190, 255), 2)
        cv2.polylines(out, [danger_poly], True, (0, 0, 255), 2)

    for obj in objects:
        if obj["person"]:
            label, color = "PERSON", (255, 150, 0)
        elif obj["forklift"]:
            label, color = "FORKLIFT", (0, 230, 100)
        else:
            label, color = f'CLASS {obj["class_id"]}', (210, 210, 210)

        x1, y1, x2, y2 = obj["x1"], obj["y1"], obj["x2"], obj["y2"]
        cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
        cv2.putText(
            out, f'{label} ID:{obj["track_id"]} {obj["confidence"]:.2f}',
            (x1, max(20, y1 - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2,
        )
        cv2.circle(out, (obj["cx"], obj["foot_y"]), 5, (255, 255, 255), -1)

    cv2.putText(out, title, (12, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
    cv2.putText(
        out, "YELLOW=WARNING ZONE | RED=DANGER ZONE | DEMO GEOMETRY",
        (12, h - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (0, 230, 255), 1,
    )
    return out


def camera_panel(frame, title, connected, objects, warning, danger):
    if frame is None:
        return camera_module.create_panel(None, title, connected)
    annotated = draw_camera(frame, objects, warning, danger, title)
    return camera_module.create_panel(annotated, title, connected)


def dashboard(static_state, dynamic_state, overall, static_people, dynamic_people, reasons):
    width = camera_module.PANEL_WIDTH * 2
    image = np.zeros((190, width, 3), dtype=np.uint8)

    cv2.rectangle(image, (15, 15), (280, 100), COLORS[overall], -1)
    cv2.putText(image, overall, (35, 75), cv2.FONT_HERSHEY_DUPLEX, 1.5, (255, 255, 255), 3)

    cv2.putText(
        image, f"STATIC: {static_state} | People: {static_people}",
        (310, 38), cv2.FONT_HERSHEY_SIMPLEX, 0.68, COLORS[static_state], 2,
    )
    cv2.putText(
        image, f"DYNAMIC: {dynamic_state} | People: {dynamic_people}",
        (310, 75), cv2.FONT_HERSHEY_SIMPLEX, 0.68, COLORS[dynamic_state], 2,
    )
    cv2.putText(
        image, "CPU | YOLOv8 + ByteTrack | SIMULATED LIGHTS / BUZZER",
        (310, 112), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (220, 220, 220), 1,
    )

    for index, level in enumerate(("GREEN", "YELLOW", "RED")):
        active = overall == level or (overall == "FAULT" and level == "RED")
        cv2.circle(
            image, (920 + index * 75, 55), 23,
            COLORS[level] if active else (55, 55, 55), -1,
        )

    buzzer_on = overall in ("RED", "FAULT")
    cv2.putText(
        image, "BUZZER: ON" if buzzer_on else "BUZZER: OFF",
        (900, 125), cv2.FONT_HERSHEY_SIMPLEX, 0.65,
        COLORS["RED"] if buzzer_on else (190, 190, 190), 2,
    )

    summary = "; ".join(reasons) if reasons else "No warning condition"
    cv2.putText(
        image, summary[:135], (15, 155),
        cv2.FONT_HERSHEY_SIMPLEX, 0.43, (220, 220, 220), 1,
    )
    cv2.putText(
        image, "Q/ESC: quit | D: toggle demo zones",
        (900, 165), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (190, 190, 190), 1,
    )
    return image


def main():
    global ZONES_ENABLED

    if not MODEL_PATH.is_file():
        raise FileNotFoundError(
            f"Model not found: {MODEL_PATH}. Put best.pt in C:\\DATN\\models\\best.pt"
        )

    print("[INFO] Loading YOLOv8 models on CPU...")
    print("[INFO] RTSP source is read directly from two_cameras.py")
    model_static = YOLO(str(MODEL_PATH))
    model_dynamic = YOLO(str(MODEL_PATH))
    person_static, forklift_static = get_class_ids(model_static)
    person_dynamic, forklift_dynamic = get_class_ids(model_dynamic)

    # Reuse original CameraReader and the RTSP address already configured in two_cameras.py.
    print("[INFO] Starting original camera readers...")
    cam_static = camera_module.CameraReader(
        camera_module.LAPTOP_CAMERA_INDEX, "Static Camera - Laptop", is_network=False
    )
    cam_dynamic = camera_module.CameraReader(
        camera_module.PHONE_RTSP_URL, "Dynamic Camera - iPhone", is_network=True
    )

    cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(
        WINDOW_NAME,
        camera_module.PANEL_WIDTH * 2,
        camera_module.PANEL_HEIGHT + 190,
    )

    objects_static, objects_dynamic = [], []
    state_static = state_dynamic = "FAULT"
    reasons_static, reasons_dynamic = ["Waiting for webcam"], ["Waiting for RTSP"]
    count_static = count_dynamic = 0
    last_static = last_dynamic = 0.0

    print("[RUNNING] Press Q/ESC to quit; D toggles demo zones.")
    print(f"[CONFIG] confidence={CONFIDENCE}, imgsz={IMGSZ}, infer_every={INFER_EVERY_N_FRAMES}")

    try:
        while True:
            frame_static, connected_static = cam_static.read()
            frame_dynamic, connected_dynamic = cam_dynamic.read()

            if frame_static is not None and connected_static:
                count_static += 1
                if count_static % INFER_EVERY_N_FRAMES == 0:
                    try:
                        objects_static = track_objects(
                            model_static, frame_static, person_static, forklift_static
                        )
                        state_static, reasons_static = assess_static(
                            objects_static, frame_static.shape
                        )
                        last_static = time.time()
                    except Exception as exc:
                        state_static, reasons_static = "FAULT", [f"Static AI error: {exc}"]
            else:
                state_static, reasons_static = "FAULT", ["Static webcam disconnected"]

            if frame_dynamic is not None and connected_dynamic:
                count_dynamic += 1
                if count_dynamic % INFER_EVERY_N_FRAMES == 0:
                    try:
                        objects_dynamic = track_objects(
                            model_dynamic, frame_dynamic, person_dynamic, forklift_dynamic
                        )
                        state_dynamic, reasons_dynamic = assess_dynamic(
                            objects_dynamic, frame_dynamic.shape
                        )
                        last_dynamic = time.time()
                    except Exception as exc:
                        state_dynamic, reasons_dynamic = "FAULT", [f"Dynamic AI error: {exc}"]
            else:
                state_dynamic, reasons_dynamic = "FAULT", ["Phone RTSP disconnected"]

            if connected_static and last_static and time.time() - last_static > STALE_AFTER_SECONDS:
                state_static, reasons_static = "FAULT", ["Static inference timeout"]
            if connected_dynamic and last_dynamic and time.time() - last_dynamic > STALE_AFTER_SECONDS:
                state_dynamic, reasons_dynamic = "FAULT", ["Dynamic inference timeout"]

            overall = fuse(state_static, state_dynamic, connected_static, connected_dynamic)

            panel_static = camera_panel(
                frame_static, "CAMERA 01 - STATIC", connected_static,
                objects_static, STATIC_WARNING, STATIC_DANGER,
            )
            panel_dynamic = camera_panel(
                frame_dynamic, "CAMERA 02 - DYNAMIC", connected_dynamic,
                objects_dynamic, DYNAMIC_WARNING, DYNAMIC_DANGER,
            )

            people_static = sum(obj["person"] for obj in objects_static)
            people_dynamic = sum(obj["person"] for obj in objects_dynamic)
            reasons = reasons_static + reasons_dynamic

            view = np.vstack((
                np.hstack((panel_static, panel_dynamic)),
                dashboard(
                    state_static, state_dynamic, overall,
                    people_static, people_dynamic, reasons,
                ),
            ))
            cv2.imshow(WINDOW_NAME, view)

            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
            if key == ord("d"):
                ZONES_ENABLED = not ZONES_ENABLED
                print("[ZONE] Demo zones:", "ON" if ZONES_ENABLED else "OFF")

    except KeyboardInterrupt:
        print("[INFO] Keyboard interrupt.")
    finally:
        cam_static.stop()
        cam_dynamic.stop()
        cv2.destroyAllWindows()
        print("[INFO] System stopped.")


if __name__ == "__main__":
    main()
