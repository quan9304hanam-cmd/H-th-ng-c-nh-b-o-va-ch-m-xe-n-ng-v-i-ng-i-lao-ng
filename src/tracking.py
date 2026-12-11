"""Store recent trajectories for tracked objects."""

from collections import defaultdict, deque
import cv2
import numpy as np


class ObjectTracker:
    """Trajectory/history manager; ByteTrack itself runs inside YOLO.track()."""

    def __init__(self, max_history=50):
        self.max_history = max_history
        self.trajectories = defaultdict(
            lambda: deque(maxlen=self.max_history)
        )
        self.latest_objects = {}

    def update(self, objects, frame_number, timestamp_sec):
        for obj in objects:
            track_id = obj["track_id"]
            self.trajectories[track_id].append(
                (int(frame_number), float(timestamp_sec),
                 float(obj["cx"]), float(obj["cy"]))
            )
            self.latest_objects[track_id] = {
                **obj,
                "frame": int(frame_number),
                "time_sec": float(timestamp_sec),
            }

    def get_trajectory(self, track_id):
        return list(self.trajectories.get(track_id, []))

    def get_all_objects(self):
        return dict(self.latest_objects)

    def draw_trajectories(self, frame):
        for track_id, points in self.trajectories.items():
            if len(points) < 2:
                continue

            pts = np.array(
                [(int(p[2]), int(p[3])) for p in points],
                dtype=np.int32
            ).reshape((-1, 1, 2))

            cv2.polylines(frame, [pts], False, (255, 180, 0), 2)
            x, y = int(points[-1][2]), int(points[-1][3])
            cv2.putText(
                frame, f"ID {track_id}", (x + 6, y - 6),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 180, 0), 2
            )
        return frame
