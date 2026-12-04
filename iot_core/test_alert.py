import paho.mqtt.publish as publish
import json

# Cấu hình MQTT (Khớp với môi trường test local của bạn)
node_id = "NODE_2E3AA1"
topic = f"factory/nodes/{node_id}"
broker = "127.0.0.1" 
port = 1883 

# Tạo gói tin có nồng độ khói vượt ngưỡng 500
payload = json.dumps({
    "node_id": node_id,
    "smoke": 650.5
})

print(f"Chuẩn bị gửi dữ liệu khói giả lập lên topic: {topic}")

try:
    publish.single(topic, payload=payload, hostname=broker, port=port)
    print(f"Đã bắn thành công payload: {payload}")
    print("=> Hãy mở terminal đang chạy 'python manage.py run_mqtt' để xem Server phản hồi ngắt điện và kiểm tra hộp thư Email!")
except Exception as e:
    print(f"Lỗi khi gửi dữ liệu: {e}")