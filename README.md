# IoT Core Server (Django & MQTT)

Hệ thống máy chủ trung tâm IoT xây dựng bằng **Django** kết hợp **MQTT Broker** (hỗ trợ song song **HiveMQ Cloud TLS** và **Mosquitto Local LAN**), dùng để thu thập dữ liệu cảm biến, điều khiển thiết bị từ xa, hẹn giờ tự động, quản lý cập nhật firmware OTA và cảnh báo cháy khẩn cấp.

---

## Tính năng chính

- **Kết nối MQTT kép (Dual MQTT Broker):**
  - **Cloud:** HiveMQ Cloud qua TLS (cổng `8883`).
  - **Local LAN:** Eclipse Mosquitto chạy trong Docker Compose (cổng `1883`).
  - Lắng nghe đồng thời các topic `factory/nodes/#` và gửi lệnh điều khiển qua `factory/nodes/<node_id>/control` với QoS 1.
- **Thu thập & giám sát dữ liệu cảm biến:**
  - Lưu trữ dữ liệu nhiệt độ, độ ẩm, ADC mở rộng (`ext_adc`), Digital mở rộng (`ext_dig`) và nồng độ khói MQ2 (`smoke`) theo từng `NodeDevice`.
  - Hỗ trợ nhận dữ liệu qua cả **MQTT worker** (`python manage.py run_mqtt`) và **HTTP API** (`/data/`).
  - Theo dõi trạng thái trực tuyến (`is_online` trong vòng 120 giây) và loại kết nối (`WiFi`, `Ethernet`, `ESP-NOW`).
- **Điều khiển thiết bị & Hẹn giờ:**
  - Quản lý CRUD các node IoT trên giao diện Web Dashboard (`/`).
  - Điều khiển từ xa các ngõ ra `relay_0`, `relay_1`, `mosfet_0`, `mosfet_1` (`/node/<node_id>/control/`).
  - Tạo và xóa lịch hẹn giờ bật/tắt tự động (`DeviceTimer`).
  - Hỗ trợ đăng nhập **Guest** chỉ xem (`/guest-login/`), chặn thao tác ghi/xóa ở backend đối với tài khoản không phải superuser.
- **Cảnh báo cháy tự động & Ngắt điện khẩn cấp:**
  - Khi phát hiện nồng độ khói MQ2 vượt ngưỡng nguy hiểm, `mqtt_worker` tự động gửi lệnh ngắt toàn bộ Relay/MOSFET và hủy timer trên node.
  - Gửi cảnh báo qua **Email (Gmail SMTP SSL)** và **Telegram Call (CallMeBot)** kèm cơ chế chống spam (cooldown 300 giây / 5 phút).
- **Quản lý Firmware OTA:**
  - Upload và quản lý các file firmware `.bin` tại `/ota/` (`Firmware` model).

---

## Kiến trúc dịch vụ (Docker Compose)

| Dịch vụ | Container | Mô tả | Cổng |
| :--- | :--- | :--- | :--- |
| `web` | `iot_django_web` | Django Web Server chạy bằng Gunicorn (3 workers) | `8000` |
| `mqtt_worker` | `iot_mqtt_worker` | Tiến trình nền `python manage.py run_mqtt` xử lý MQTT, DB và cảnh báo | - |
| `mosquitto` | `iot_mosquitto` | Eclipse Mosquitto MQTT Broker cho mạng LAN nội bộ | `1883` |

---

## Mô hình dữ liệu (`node_api/models.py`)

- `NodeDevice`: Lưu `node_id` (PK), `name`, `location`, `api_key` (tự sinh 32 ký tự hex), `mqtt_topic` (mặc định `factory/nodes/<node_id>`), `connection_type`, `last_seen`.
- `NodeData`: Lưu `temperature`, `humidity`, `ext_adc`, `ext_dig`, `smoke`, `timestamp` liên kết tới `NodeDevice`.
- `DeviceTimer`: Lưu lịch bật/tắt `device_name`, `action` (`1` = ON, `0` = OFF), `hour`, `minute`.
- `Firmware`: Lưu `version`, file `.bin` (`upload_to='firmwares/'`), `description`, `uploaded_at`.

---

## Cấu trúc thư mục

```text
iot-core-server-django-mqtt/
├── Dockerfile
├── docker-compose.yml
├── mosquitto.conf
├── requirements.txt
├── manage.py
├── iot_core/
│   ├── settings.py
│   ├── urls.py
│   ├── wsgi.py
│   ├── asgi.py
│   ├── test_alert.py
│   └── test_mqtt.py
└── node_api/
    ├── models.py
    ├── views.py
    ├── urls.py
    ├── admin.py
    ├── management/commands/run_mqtt.py
    ├── migrations/
    ├── static/node_api/
    └── templates/node_api/
```

---

## Hướng dẫn cài đặt & chạy

### Yêu cầu
- Đã cài đặt **Docker** và **Docker Compose** (hoặc Python 3.10+ nếu chạy trực tiếp).

### Khởi chạy bằng Docker Compose

```bash
docker compose up -d --build
```

Sau khi khởi động thành công:
- Truy cập Web Dashboard tại: `http://localhost:8000`
- Đăng nhập quản trị tại: `http://localhost:8000/login/` hoặc dùng chế độ khách tại `http://localhost:8000/guest-login/`
- Mosquitto Local Broker lắng nghe tại cổng `1883` (đang bật `allow_anonymous true` trong `mosquitto.conf`).

### Chạy thủ công (không dùng Docker)

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver 0.0.0.0:8000
```

Mở thêm một terminal khác để chạy worker MQTT:

```bash
python manage.py run_mqtt
```

---

## Lưu ý bảo mật (Quan trọng)

Trước khi triển khai ra môi trường production, hãy chuyển các thông tin cấu hình đang ghi trực tiếp trong `node_api/views.py` và `node_api/management/commands/run_mqtt.py` (tài khoản HiveMQ Cloud, mật khẩu SMTP Gmail, `SECRET_KEY` Django) sang biến môi trường (`.env`) và cấu hình xác thực cho Mosquitto thay vì `allow_anonymous true`.
