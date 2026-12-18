"""Capture and display static webcam + forklift-mounted RTSP camera."""
import os
import cv2
import numpy as np
import threading
import time

STATIC_CAMERA_INDEX = int(os.getenv("STATIC_CAMERA_INDEX", "0"))
RTSP_URL = os.getenv("FORKLIFT_RTSP_URL", "")
PANEL_WIDTH, PANEL_HEIGHT = 640, 400
WINDOW_NAME = "FORKLIFT SAFETY MONITOR"


class CameraReader:
    def __init__(self, source, name, is_network=False):
        self.source, self.name, self.is_network = source, name, is_network
        self.frame = None
        self.connected = False
        self.frame_timestamp = None
        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.thread = threading.Thread(target=self.update, daemon=True)
        self.thread.start()

    def open_camera(self):
        backends = [cv2.CAP_FFMPEG, cv2.CAP_ANY] if self.is_network else [
            cv2.CAP_DSHOW, cv2.CAP_MSMF, cv2.CAP_ANY
        ]
        for backend in backends:
            try:
                if self.is_network:
                    params = []
                    if hasattr(cv2, "CAP_PROP_OPEN_TIMEOUT_MSEC"):
                        params += [cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 5000]
                    if hasattr(cv2, "CAP_PROP_READ_TIMEOUT_MSEC"):
                        params += [cv2.CAP_PROP_READ_TIMEOUT_MSEC, 3000]
                    cap = cv2.VideoCapture(self.source, backend, params) if params else cv2.VideoCapture(self.source, backend)
                else:
                    cap = cv2.VideoCapture(self.source, backend)
                if cap.isOpened():
                    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                    if not self.is_network:
                        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
                        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
                    print(f"[OK] {self.name} connected")
                    return cap
                cap.release()
            except Exception as exc:
                print(f"[ERROR] {self.name}: {exc}")
        return None

    def update(self):
        while not self.stop_event.is_set():
            cap = self.open_camera()
            if cap is None:
                with self.lock:
                    self.connected = False
                print(f"[WAIT] Connecting {self.name}...")
                self.stop_event.wait(2)
                continue
            failures = 0
            while not self.stop_event.is_set():
                ok, frame = cap.read()
                if ok and frame is not None:
                    with self.lock:
                        self.frame = frame
                        self.frame_timestamp = time.time()
                        self.connected = True
                    failures = 0
                else:
                    failures += 1
                    if failures >= 5:
                        print(f"[LOST] {self.name}")
                        break
                    self.stop_event.wait(0.05)
            cap.release()
            with self.lock:
                self.connected = False
            if not self.stop_event.is_set():
                self.stop_event.wait(1)

    def read(self):
        with self.lock:
            frame = self.frame.copy() if self.frame is not None else None
            return frame, self.connected, self.frame_timestamp

    def stop(self):
        self.stop_event.set()
        self.thread.join(timeout=4)


def create_panel(frame, title, connected):
    panel = np.zeros((PANEL_HEIGHT, PANEL_WIDTH, 3), dtype=np.uint8)
    header, footer = 42, 32
    available_h = PANEL_HEIGHT - header - footer
    if frame is not None:
        h, w = frame.shape[:2]
        scale = min(PANEL_WIDTH / w, available_h / h)
        nw, nh = int(w * scale), int(h * scale)
        resized = cv2.resize(frame, (nw, nh))
        x, y = (PANEL_WIDTH - nw) // 2, header + (available_h - nh) // 2
        panel[y:y + nh, x:x + nw] = resized
    else:
        cv2.putText(panel, "WAITING FOR CAMERA...", (100, PANEL_HEIGHT // 2),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (180, 180, 180), 2)
    cv2.rectangle(panel, (0, 0), (PANEL_WIDTH, header), (45, 45, 45), -1)
    cv2.putText(panel, title, (15, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
    fy = PANEL_HEIGHT - footer
    cv2.rectangle(panel, (0, fy), (PANEL_WIDTH, PANEL_HEIGHT), (35, 35, 35), -1)
    status = "CONNECTED" if connected else "DISCONNECTED"
    color = (0, 255, 0) if connected else (0, 0, 255)
    cv2.putText(panel, status, (15, PANEL_HEIGHT - 9),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
    return panel


def main():
    if not RTSP_URL:
        raise RuntimeError("Set FORKLIFT_RTSP_URL to the dynamic camera RTSP URL.")
    static_cam = CameraReader(STATIC_CAMERA_INDEX, "Static Camera")
    dynamic_cam = CameraReader(RTSP_URL, "Dynamic Camera", is_network=True)
    cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(WINDOW_NAME, PANEL_WIDTH * 2, PANEL_HEIGHT)
    try:
        while True:
            fs, ss, ts = static_cam.read()
            fd, sd, td = dynamic_cam.read()
            left = create_panel(fs, "CAMERA 01 - STATIC", ss)
            right = create_panel(fd, "CAMERA 02 - DYNAMIC", sd)
            cv2.imshow(WINDOW_NAME, np.hstack([left, right]))
            if (cv2.waitKey(1) & 0xFF) in (ord("q"), 27):
                break
    except KeyboardInterrupt:
        pass
    finally:
        static_cam.stop()
        dynamic_cam.stop()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
