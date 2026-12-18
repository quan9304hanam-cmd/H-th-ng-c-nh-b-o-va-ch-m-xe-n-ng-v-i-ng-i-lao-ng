# Two-camera capture

Captures the local webcam (static view) and forklift-mounted RTSP stream
(dynamic view), reconnects after stream loss, and displays both feeds.
`CameraReader.read()` returns `(frame, connected, receive_timestamp)`.

Set the RTSP URL as an environment variable. Do not commit credentials.

Windows PowerShell:
```powershell
$env:STATIC_CAMERA_INDEX="0"
$env:FORKLIFT_RTSP_URL="rtsp://USERNAME:PASSWORD@CAMERA_IP:PORT/PATH"
python camera_system/two_cameras.py
```

This is a capture/display module only. YOLO, ByteTrack, risk assessment
and ESP32 output still require integration and end-to-end validation.
