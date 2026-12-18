# Forklift–Pedestrian Collision Warning System

Nguyên mẫu nghiên cứu cảnh báo nguy cơ va chạm giữa người lao động và xe nâng trong nhà kho. Phiên bản này tích hợp hai camera, YOLOv8, ByteTrack, đánh giá vùng nguy hiểm và đầu ra đèn/còi ESP32.

## 1. Kiến trúc

1. **Camera tĩnh:** webcam/laptop hoặc camera cố định đặt cao, nhìn chéo khu vực giao nhau.
2. **Camera động:** camera phía trước xe nâng, truyền hình ảnh qua RTSP.
3. **Nhận diện:** YOLOv8 nhận diện các lớp `person` và `forklift`.
4. **Theo dõi:** ByteTrack chạy độc lập trên từng camera để tránh dùng chung trạng thái tracker.
5. **Đánh giá nguy cơ:** dùng điểm đáy giữa bounding box của người và polygon cảnh báo/nguy hiểm riêng cho từng camera.
6. **Tổng hợp:** `RED` ưu tiên cao nhất; nếu không có `RED`, `FAULT` ưu tiên hơn `YELLOW`; chỉ `GREEN` khi cả hai camera hợp lệ và không có người trong vùng.
7. **Đầu ra:** gửi `GREEN`, `YELLOW`, `RED`, `FAULT` qua USB Serial tới ESP32 (tùy chọn).

## 2. Cấu trúc thư mục

```text
.
├── main.py                         # Chương trình tích hợp toàn hệ thống
├── .env.example                    # Mẫu biến môi trường
├── camera_system/two_cameras.py    # Thu nhận webcam + RTSP
├── training/                       # Huấn luyện YOLOv8
├── tracking/                       # ByteTrack, ID và quỹ đạo
├── risk_assessment/                # Vùng và đánh giá nguy cơ hai camera
├── esp32_output/                   # Python Serial và firmware ESP32
├── models/                         # Đặt best.pt tại đây (không commit)
└── outputs/                        # Kết quả thử nghiệm
```

## 3. Cài đặt trên Windows

Khuyến nghị Python 3.11 và môi trường ảo riêng:

```powershell
cd C:\DATN
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Nếu PowerShell chặn kích hoạt môi trường:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## 4. Cấu hình trước khi chạy

- Đặt trọng số mô hình tại `models/best.pt`.
- Không lưu mật khẩu RTSP trong mã nguồn hoặc Git. Thiết lập URL camera động trong PowerShell:

```powershell
$env:FORKLIFT_RTSP_URL="rtsp://USERNAME:PASSWORD@CAMERA_IP:PORT/PATH"
$env:STATIC_CAMERA_INDEX="0"
$env:YOLO_DEVICE="cpu"
$env:YOLO_IMGSZ="416"
$env:YOLO_CONF="0.25"
$env:INFER_EVERY_N_FRAMES="2"
```

Thay URL mẫu bằng URL thực tế của ứng dụng camera trên điện thoại. Nếu camera RTSP yêu cầu tài khoản, kiểm tra đúng username, password, IP, port và đường dẫn stream.

## 5. Hiệu chuẩn vùng cảnh báo/nguy hiểm

Chỉnh hai file:

- `risk_assessment/configs/static_camera.json`
- `risk_assessment/configs/dynamic_camera.json`

Ví dụ định dạng polygon (tọa độ chuẩn hóa 0..1):

```json
"warning_zone": [[0.10,0.35],[0.90,0.35],[0.98,0.95],[0.02,0.95]],
"danger_zone": [[0.30,0.60],[0.70,0.60],[0.80,0.98],[0.20,0.98]]
```

Đây chỉ là ví dụ cú pháp, KHÔNG phải vùng đã hiệu chuẩn. Phải lấy ảnh thực tế của từng camera và xác định polygon đúng theo phối cảnh. Để trống polygon, chương trình cố ý báo `FAULT`, không tự ý kết luận `GREEN` khi chưa cấu hình vùng.

## 6. Chạy toàn hệ thống

```powershell
python main.py
```

Tùy chọn:

```powershell
python main.py --model models/best.pt --device cpu --imgsz 416 --conf 0.25
```

Phím `Q` hoặc `ESC` để thoát. Có thể dùng `--no-display` để chạy không mở cửa sổ giao diện.

## 7. Kết nối ESP32 (tùy chọn)

Nạp `esp32_output/esp32/warning_output.ino` vào ESP32. Sơ đồ chân mặc định:

- LED xanh: GPIO25
- LED vàng: GPIO26
- LED đỏ: GPIO27
- Buzzer: GPIO18 (qua transistor/MOSFET nếu dòng tải vượt khả năng GPIO)

Đóng Serial Monitor của Arduino IDE trước khi chạy Python. Xác định cổng COM trong Device Manager rồi chạy:

```powershell
$env:ESP32_COM_PORT="COM5"
python main.py
```

Thay `COM5` bằng cổng thực tế. Bỏ trống `ESP32_COM_PORT` nếu chỉ muốn chạy giao diện mô phỏng. Giao thức 115200 baud, mỗi lệnh kết thúc bằng newline.

## 8. Huấn luyện mô hình

Chuẩn bị file YAML dataset với thứ tự lớp:

- class 0: `person`
- class 1: `forklift`

Sao chép `training/data.yaml.example` thành `training/data.yaml`, sửa đường dẫn dataset, sau đó:

```powershell
$env:DATA_YAML="C:\path\to\dataset\data.yaml"
python training/train.py
```

Mặc định script huấn luyện YOLOv8s 100 epochs, patience 20, batch 16, image size 640. Điều chỉnh batch/device theo GPU và bộ nhớ có sẵn.

## 9. Kiểm thử

```powershell
pytest risk_assessment/tests -q
python -m compileall -q main.py camera_system tracking risk_assessment esp32_output training
```

Các unit test chỉ kiểm tra logic tổng hợp trạng thái. Chúng không thay thế thử nghiệm video, hiệu chuẩn camera, kiểm tra thời gian thực hoặc kiểm tra mạch ESP32.

## 10. Giới hạn và an toàn

- Model hiện tại chỉ nhận diện `person` và `forklift`; chưa nhận diện pallet, kệ, thùng hàng hoặc vật cản khác nếu chưa bổ sung dữ liệu và huấn luyện lại.
- Polygon phải hiệu chuẩn riêng theo từng góc camera.
- Ngưỡng khoảng cách/thời gian va chạm chưa được suy ra từ hình ảnh 2D; hệ thống hiện đánh giá theo vùng ảnh, không phải đo khoảng cách thực tế.
- Cần đánh giá false positive, false negative, độ trễ, mất khung hình, ID switch và tình huống che khuất trên video đại diện.
- Đây là nguyên mẫu nghiên cứu/đồ án, không phải hệ thống an toàn công nghiệp được chứng nhận và không được dùng làm phương tiện bảo vệ duy nhất cho người lao động.
- Không commit RTSP credentials, video riêng tư, dataset hoặc trọng số mô hình vào repository công khai.
