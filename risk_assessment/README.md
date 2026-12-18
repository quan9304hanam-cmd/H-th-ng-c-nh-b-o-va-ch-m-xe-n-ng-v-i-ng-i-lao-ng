# Khối 4 – Đánh giá rủi ro hai camera

## Thiết kế
- Camera tĩnh: lắp cao nhìn chéo khu vực giao nhau.
- Camera động: lắp phía trước xe nâng.
- YOLO + ByteTrack cung cấp objects có track_id, class_name, confidence, x1,y1,x2,y2.
- Điểm kiểm tra vùng là bottom-center bbox: ((x1+x2)/2, y2).
- Polygon warning/danger độc lập cho từng camera, tọa độ chuẩn hóa 0..1.

## Giới hạn lớp nhận diện
Model hiện có của dự án được huấn luyện với 2 lớp `person` và `forklift`.
Do đó “all_detected” hiện chỉ có thể nghĩa là tất cả lớp mà model thực sự nhận diện.
Cấu hình mặc định dùng `person` làm đối tượng gây rủi ro khi vào vùng. Forklift được ghi nhận,
nhưng không tự động coi chiếc xe nâng (đang gắn camera) là vật cản. Muốn phát hiện pallet,
kệ hàng, kiện hàng... cần bổ sung lớp tương ứng vào dataset và huấn luyện lại.

## Cài đặt
`pip install opencv-python numpy`

## Tích hợp
```python
import sys, time
sys.path.append("src")
from risk_assessment import TwoCameraRiskAssessment

risk = TwoCameraRiskAssessment(
    config_dir="configs",
    class_names={0:"person", 1:"forklift"},
    max_frame_age_s=1.0
)
result = risk.evaluate(
    static_objects=objects_static, static_frame=frame_static,
    dynamic_objects=objects_dynamic, dynamic_frame=frame_dynamic,
    static_timestamp=time.time(), dynamic_timestamp=time.time()
)
print(result["level"], result["reasons"])
```
Nếu tracker của bạn trả `cx,cy` thay bbox thì module chấp nhận, nhưng bbox được khuyến nghị.

## Cấu hình vùng
Thay các mảng rỗng trong hai JSON bằng polygon ít nhất 3 điểm:
```json
"warning_zone": [[0.10,0.35],[0.90,0.35],[0.98,0.95],[0.02,0.95]],
"danger_zone": [[0.30,0.60],[0.70,0.60],[0.80,0.98],[0.20,0.98]]
```
Đây chỉ là ví dụ định dạng, KHÔNG phải tọa độ thực của camera. Module trả FAULT khi vùng chưa cấu hình.

## Tổng hợp
RED nếu bất kỳ camera nào báo RED; nếu không có RED thì FAULT thắng YELLOW;
YELLOW nếu có cảnh báo; GREEN chỉ khi cả hai camera hợp lệ và GREEN.

## An toàn
Đây là nguyên mẫu nghiên cứu, không phải thiết bị an toàn công nghiệp được chứng nhận.
Phải kiểm thử với video thực, đo false negative/false positive, xác minh vùng và cơ chế fail-safe
trước khi triển khai tại kho.
