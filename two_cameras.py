
import cv2
import numpy as np
import threading
import time

# ==================================================
# 1. CAU HINH HE THONG
# ==================================================

# Webcam tich hop tren laptop
LAPTOP_CAMERA_INDEX = 0

# Dan dia chi RTSP thuc te tu ung dung tren iPhone
PHONE_RTSP_URL = "rtsp://admin:Cam12345@192.168.1.79:8554/live"

# Kich thuoc moi khung camera
PANEL_WIDTH = 640
PANEL_HEIGHT = 400

WINDOW_NAME = "FORKLIFT SAFETY MONITOR"

# ==================================================
# 2. LOP QUAN LY CAMERA
# ==================================================

class CameraReader:

    def __init__(self, source, name, is_network=False):

        self.source = source
        self.name = name
        self.is_network = is_network

        self.frame = None
        self.connected = False

        self.lock = threading.Lock()
        self.stop_event = threading.Event()

        # Chay doc camera tren luong rieng
        self.thread = threading.Thread(
            target=self.update,
            daemon=True
        )

        self.thread.start()

    # ----------------------------------------------
    # Mo camera
    # ----------------------------------------------

    def open_camera(self):

        if self.is_network:
            backends = [cv2.CAP_FFMPEG, cv2.CAP_ANY]
        else:
            backends = [
                cv2.CAP_DSHOW,
                cv2.CAP_MSMF,
                cv2.CAP_ANY
            ]

        for backend in backends:

            try:
                if self.is_network:
                    # Thiet lap timeout neu backend ho tro
                    params = []

                    if hasattr(cv2, "CAP_PROP_OPEN_TIMEOUT_MSEC"):
                        params += [
                            cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 5000
                        ]

                    if hasattr(cv2, "CAP_PROP_READ_TIMEOUT_MSEC"):
                        params += [
                            cv2.CAP_PROP_READ_TIMEOUT_MSEC, 3000
                        ]

                    if params:
                        cap = cv2.VideoCapture(
                            self.source,
                            backend,
                            params
                        )
                    else:
                        cap = cv2.VideoCapture(
                            self.source,
                            backend
                        )

                else:
                    cap = cv2.VideoCapture(
                        self.source,
                        backend
                    )

                if cap.isOpened():

                    cap.set(
                        cv2.CAP_PROP_BUFFERSIZE,
                        1
                    )

                    if not self.is_network:
                        cap.set(
                            cv2.CAP_PROP_FRAME_WIDTH,
                            1280
                        )

                        cap.set(
                            cv2.CAP_PROP_FRAME_HEIGHT,
                            720
                        )

                    print(f"[OK] {self.name} connected")
                    return cap

                cap.release()

            except Exception as error:
                print(f"[ERROR] {self.name}: {error}")

        return None

    # ----------------------------------------------
    # Doc frame lien tuc
    # ----------------------------------------------

    def update(self):

        while not self.stop_event.is_set():

            cap = self.open_camera()

            if cap is None:

                with self.lock:
                    self.connected = False

                print(f"[WAIT] Connecting {self.name}...")

                self.stop_event.wait(2)
                continue

            fail_count = 0

            while not self.stop_event.is_set():

                ret, frame = cap.read()

                if ret and frame is not None:

                    with self.lock:
                        self.frame = frame
                        self.connected = True

                    fail_count = 0

                else:

                    fail_count += 1

                    if fail_count >= 5:
                        print(f"[LOST] {self.name}")
                        break

                    self.stop_event.wait(0.05)

            cap.release()

            with self.lock:
                self.connected = False

            if not self.stop_event.is_set():
                self.stop_event.wait(1)

    # ----------------------------------------------
    # Lay frame hien tai
    # ----------------------------------------------

    def read(self):

        with self.lock:

            frame = None

            if self.frame is not None:
                frame = self.frame.copy()

            return frame, self.connected

    # ----------------------------------------------
    # Dong camera
    # ----------------------------------------------

    def stop(self):

        self.stop_event.set()

        self.thread.join(timeout=4)

# ==================================================
# 3. TAO KHUNG HIEN THI CAMERA
# ==================================================

def create_panel(frame, title, connected):

    panel = np.zeros(
        (PANEL_HEIGHT, PANEL_WIDTH, 3),
        dtype=np.uint8
    )

    header_height = 42
    footer_height = 32

    image_height = PANEL_HEIGHT - header_height - footer_height

    # Khu vuc hien thi hinh anh
    if frame is not None:

        h, w = frame.shape[:2]

        # Giu nguyen ti le hinh anh
        scale = min(
            PANEL_WIDTH / w,
            image_height / h
        )

        new_w = int(w * scale)
        new_h = int(h * scale)

        resized = cv2.resize(
            frame,
            (new_w, new_h)
        )

        x = (PANEL_WIDTH - new_w) // 2
        y = header_height + (image_height - new_h) // 2

        panel[
            y:y + new_h,
            x:x + new_w
        ] = resized

    else:

        message = "WAITING FOR CAMERA..."

        cv2.putText(
            panel,
            message,
            (150, PANEL_HEIGHT // 2),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (180, 180, 180),
            2
        )

    # Thanh tieu de
    cv2.rectangle(
        panel,
        (0, 0),
        (PANEL_WIDTH, header_height),
        (45, 45, 45),
        -1
    )

    cv2.putText(
        panel,
        title,
        (15, 28),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        (255, 255, 255),
        2
    )

    # Thanh trang thai
    footer_y = PANEL_HEIGHT - footer_height

    cv2.rectangle(
        panel,
        (0, footer_y),
        (PANEL_WIDTH, PANEL_HEIGHT),
        (35, 35, 35),
        -1
    )

    if connected:
        status = "CONNECTED"
        color = (0, 255, 0)

    else:
        status = "DISCONNECTED"
        color = (0, 0, 255)

    cv2.putText(
        panel,
        status,
        (15, PANEL_HEIGHT - 9),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        color,
        2
    )

    return panel

# ==================================================
# 4. CHUONG TRINH CHINH
# ==================================================

def main():

    print("===================================")
    print(" FORKLIFT SAFETY CAMERA SYSTEM")
    print("===================================")

    # Khoi tao camera laptop
    camera_static = CameraReader(
        LAPTOP_CAMERA_INDEX,
        "Static Camera - Laptop",
        is_network=False
    )

    # Khoi tao camera iPhone
    camera_dynamic = CameraReader(
        PHONE_RTSP_URL,
        "Dynamic Camera - iPhone",
        is_network=True
    )

    cv2.namedWindow(
        WINDOW_NAME,
        cv2.WINDOW_NORMAL
    )

    cv2.resizeWindow(
        WINDOW_NAME,
        PANEL_WIDTH * 2,
        PANEL_HEIGHT
    )

    print("Press Q or ESC to exit")

    try:

        while True:

            # Doc camera tinh
            frame_static, status_static = camera_static.read()

            # Doc camera dong
            frame_dynamic, status_dynamic = camera_dynamic.read()

            # Tao hai panel
            panel_static = create_panel(
                frame_static,
                "CAMERA 01 - STATIC",
                status_static
            )

            panel_dynamic = create_panel(
                frame_dynamic,
                "CAMERA 02 - DYNAMIC",
                status_dynamic
            )

            # Ghep hai khung hinh
            output = np.hstack([
                panel_static,
                panel_dynamic
            ])

            # Hien thi
            cv2.imshow(
                WINDOW_NAME,
                output
            )

            # Xu ly phim
            key = cv2.waitKey(1) & 0xFF

            if key == ord('q') or key == 27:
                break

    except KeyboardInterrupt:
        print("Stopping camera system...")

    finally:

        camera_static.stop()
        camera_dynamic.stop()

        cv2.destroyAllWindows()

        print("System stopped successfully.")

# ==================================================
# 5. MAIN
# ==================================================

if __name__ == "__main__":
    main()