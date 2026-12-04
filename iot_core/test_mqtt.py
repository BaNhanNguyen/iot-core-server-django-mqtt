import paho.mqtt.publish as publish
import json
import random
import time

# Cấu hình MQTT
node_id = "NODE_6A9A5A"
api_key = "a65935241062c50f9cb88d5de6f0ee82"  # THÊM DÒNG NÀY: Thay bằng API Key thật của thiết bị
topic = f"factory/nodes/{node_id}"
broker = "127.0.0.1"
port = 1883

# Nếu Broker của bạn có cài mật khẩu, hãy thêm thông số auth vào hàm publish.single ở dưới.
# auth = {'username': "iot_admin", 'password': "MậtKhẩuCủaBạn"}

print(f"Bắt đầu gửi dữ liệu giả lập cho {node_id}...")
print("Nhấn Ctrl+C ở terminal này để dừng.\n")

try:
    # Vòng lặp gửi dữ liệu liên tục
    while True:
        # Giả lập nhiệt độ dao động từ 28 - 35 độ C, độ ẩm 60 - 85%[cite: 15]
        temp = round(random.uniform(28.0, 35.0), 1)
        humid = round(random.uniform(60.0, 85.0), 1)
        
        # Đóng gói dữ liệu thành JSON theo chuẩn Database của Django[cite: 15]
        payload = json.dumps({
            "node_id": node_id,
            "api_key": api_key,  # BẮT BUỘC: Thêm API Key để vượt qua tường lửa bảo mật
            "temperature": temp,
            "humidity": humid
        })
        
        # Bắn dữ liệu lên MQTT Broker[cite: 15]
        # Nếu Broker có pass, sửa thành: publish.single(topic, payload=payload, hostname=broker, port=port, auth=auth)
        publish.single(topic, payload=payload, hostname=broker, port=port)
        print(f"Đã gửi: {payload}")
        
        # Tạm dừng 3 giây rồi gửi điểm tiếp theo[cite: 15]
        time.sleep(3)
        
except KeyboardInterrupt:
    print("\nĐã dừng gửi dữ liệu test.")