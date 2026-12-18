"""Extract object IDs and detection information from Ultralytics tracking results."""

def extract_object_ids(result, class_names):
    """Return tracked objects in one frame.

    ByteTrack assigns/maintains track IDs. This module only extracts and
    standardizes those IDs and their detection metadata.
    """
    objects = []
    boxes = result.boxes

    if boxes is None or len(boxes) == 0 or boxes.id is None:
        return objects

    xyxy = boxes.xyxy.cpu().numpy()
    track_ids = boxes.id.int().cpu().numpy()
    class_ids = boxes.cls.int().cpu().numpy()
    confidences = boxes.conf.cpu().numpy()

    for bbox, track_id, class_id, confidence in zip(
        xyxy, track_ids, class_ids, confidences
    ):
        x1, y1, x2, y2 = map(float, bbox)
        class_id = int(class_id)

        if isinstance(class_names, dict):
            class_name = class_names.get(class_id, str(class_id))
        else:
            class_name = class_names[class_id]

        objects.append({
            "track_id": int(track_id),
            "class_id": class_id,
            "class_name": str(class_name),
            "confidence": float(confidence),
            "x1": x1, "y1": y1, "x2": x2, "y2": y2,
            "cx": (x1 + x2) / 2.0,
            "cy": (y1 + y2) / 2.0,
        })

    return objects
