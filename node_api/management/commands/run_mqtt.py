import json
import time
import threading
import smtplib
import urllib.request
import urllib.parse
from datetime import timedelta
from email.mime.text import MIMEText
import paho.mqtt.client as mqtt
from django.core.management.base import BaseCommand
from django.utils import timezone
from node_api.models import NodeDevice, NodeData, DeviceTimer

MQTT_BROKER_CLOUD = "8713ea0e01c24435884b3579227c125e.s1.eu.hivemq.cloud"
MQTT_PORT_CLOUD = 8883
MQTT_USER = "admin"      
MQTT_PASS = "admin123"  

MQTT_BROKER_LOCAL = "mosquitto" 
MQTT_PORT_LOCAL = 1883

EMAIL_SENDER = "anhnhat.coder@gmail.com"     
EMAIL_PASSWORD = "pcdufpjcyanoilkx"      
EMAIL_RECEIVER = "anhnhat.coder@gmail.com" 

class Command(BaseCommand):
    help = 'Chạy MQTT Client ngầm, lưu Database, xử lý cảnh báo cháy, dọn dẹp hẹn giờ và rác dữ liệu'

    def send_telegram_call(self, smoke_value, node_id):
        raw_text = f"Báo động đỏ! Phát hiện cháy tại trạm {node_id}. Nồng độ khói hiện tại là {smoke_value}. Hệ thống đã tự động ngắt điện."
        encoded_text = urllib.parse.quote(raw_text)
        url = f"http://api.callmebot.com/start.php?source=auth&user=@anhnhatiot&text=Smoke+Alert&lang=en-US-Standard-B"
        try:
            urllib.request.urlopen(url, timeout=10)
            self.stdout.write(self.style.SUCCESS(f"[{node_id}] Đã gọi điện cảnh báo qua Telegram!"))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Lỗi gọi Telegram: {e}"))

    def send_email_alert(self, smoke_value, node_id):
        msg = MIMEText(f"CẢNH BÁO ĐỎ: Phát hiện nồng độ khói cao nguy hiểm tại trạm {node_id}!\n\n"
                       f"Mức hiện tại: {smoke_value} ppm.\n"
                       f"Hệ thống Server đã tự động gửi lệnh ngắt nguồn điện và hủy hẹn giờ khẩn cấp.")
        msg['Subject'] = f"🔥 BÁO CHÁY TỪ TRẠM {node_id}"
        msg['From'] = EMAIL_SENDER
        msg['To'] = EMAIL_RECEIVER
        try:
            with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
                server.login(EMAIL_SENDER, EMAIL_PASSWORD)
                server.send_message(msg)
            self.stdout.write(self.style.SUCCESS(f"[{node_id}] Đã gửi Email cảnh báo!"))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Lỗi gửi mail: {e}"))

    def emergency_shutdown(self, client_cloud, client_local, node_id):
        control_topic = f"factory/nodes/{node_id}/control"
        shutdown_payload = json.dumps({"relay_0": 0, "relay_1": 0, "mosfet_0": 0, "mosfet_1": 0})
        
        client_cloud.publish(control_topic, shutdown_payload, qos=1)
        client_local.publish(control_topic, shutdown_payload, qos=1)
        
        for dev in ["relay_0", "relay_1", "mosfet_0", "mosfet_1"]:
            fake_timer = json.dumps({"timer_device": dev, "cancel_timer": True})
            client_cloud.publish(control_topic, fake_timer, qos=1)
            client_local.publish(control_topic, fake_timer, qos=1)
        
        self.stdout.write(self.style.WARNING(f"[{node_id}] Đã kích hoạt ngắt điện khẩn cấp!"))

    def handle(self, *args, **kwargs):
        last_smoke_alert = {}
        ALERT_COOLDOWN_SECONDS = 300  # 5 phút (300 giây)
        
        def on_connect_cloud(client, userdata, flags, rc):
            if rc == 0:
                self.stdout.write(self.style.SUCCESS("Đã kết nối CLOUD (HiveMQ)."))
                client.subscribe("factory/nodes/#")

        def on_connect_local(client, userdata, flags, rc):
            if rc == 0:
                self.stdout.write(self.style.SUCCESS("Đã kết nối LOCAL (Mosquitto LAN)."))
                client.subscribe("factory/nodes/#")

        def on_message(client, userdata, msg):
            try:
                payload = json.loads(msg.payload.decode('utf-8'))
                topic = msg.topic
                
                parts = topic.split('/')
                node_id = parts[2] if len(parts) >= 3 else payload.get("node_id")

                # ==========================================
                # 0. LUỒNG XIN GIỜ: SERVER CẤP GIỜ CHO ESP32
                # ==========================================
                if "/request_time" in topic:
                    if payload.get("get_time") == True:
                        now = timezone.localtime(timezone.now())
                        time_payload = json.dumps({
                            "sync_year": now.year,
                            "sync_month": now.month,
                            "sync_day": now.day,
                            "sync_hour": now.hour,
                            "sync_minute": now.minute,
                            "sync_second": now.second
                        })
                        control_topic = f"factory/nodes/{node_id}/control"
                        # Dùng chính client (Cloud hoặc Local) đã nhận yêu cầu để phản hồi lại
                        client.publish(control_topic, time_payload, qos=1)
                        self.stdout.write(self.style.SUCCESS(f"[{node_id}] Đã bắn gói tin đồng bộ giờ: {now.strftime('%H:%M:%S')}"))
                    return
                
                # ==========================================
                # 1. LUỒNG XỬ LÝ ĐIỀU KHIỂN & HẸN GIỜ (XÓA DB KHI HOÀN THÀNH)
                # ==========================================
                if "/control" in topic:
                    if payload.get("timer_triggered") == True:
                        self.stdout.write(self.style.SUCCESS(f"[{node_id}] ESP32 đã bóp cò Offline Timer!"))
                        now = timezone.localtime(timezone.now())
                        
                        for key in ["relay_0", "relay_1", "mosfet_0", "mosfet_1"]:
                            if key in payload:
                                DeviceTimer.objects.filter(
                                    node__node_id=node_id, 
                                    device_name=key,
                                    hour=now.hour,
                                    minute=now.minute
                                ).delete()
                    return 

                # ==========================================
                # 2. LUỒNG XỬ LÝ LƯU DATA CẢM BIẾN
                # ==========================================
                api_key_received = payload.get("api_key") 
                
                device = NodeDevice.objects.filter(node_id=node_id, api_key=api_key_received).first()
                if not device: return

                conn_status = payload.get("connection")
                if conn_status:
                    device.connection_type = conn_status

                device.save() 

                temp = payload.get("temperature")
                humid = payload.get("humidity")
                ext_adc = payload.get("ext_adc")
                ext_dig = payload.get("ext_dig")
                smoke_val = payload.get("smoke") or payload.get("value")
                smoke_int = None
                try:
                    if smoke_val is not None:
                        smoke_int = int(float(smoke_val))
                except Exception:
                    pass

                # Lưu dữ liệu cảm biến vào DB (bao gồm nồng độ khói)
                if temp is not None or humid is not None or smoke_int is not None:
                    NodeData.objects.create(
                        node=device, 
                        temperature=temp or 0.0, 
                        humidity=humid or 0.0, 
                        ext_adc=ext_adc, 
                        ext_dig=ext_dig,
                        smoke=smoke_int
                    )

                # ==========================================
                # XỬ LÝ CẢNH BÁO CHÁY: COOLDOWN 5 PHÚT & BẤT ĐỒNG BỘ
                # ==========================================
                if smoke_int is not None and smoke_int > 1500:
                    now_ts = time.time()
                    last_ts = last_smoke_alert.get(node_id, 0)
                    is_cooldown_expired = (now_ts - last_ts) >= ALERT_COOLDOWN_SECONDS

                    if is_cooldown_expired:
                        last_smoke_alert[node_id] = now_ts
                        self.stdout.write(self.style.ERROR(f"!!! PHÁT HIỆN CHÁY TẠI {node_id} (Khói = {smoke_int} > 1500) - GỬI CẢNH BÁO (Chu kỳ 5 phút) !!!"))
                        # Gửi Email và gọi Telegram không đồng bộ (Non-blocking) để không làm đơ MQTT loop
                        threading.Thread(target=self.send_email_alert, args=(smoke_int, node_id), daemon=True).start()
                        threading.Thread(target=self.send_telegram_call, args=(smoke_int, node_id), daemon=True).start()
                    else:
                        remaining = int(ALERT_COOLDOWN_SECONDS - (now_ts - last_ts))
                        self.stdout.write(self.style.WARNING(f"[{node_id}] Mức khói cao ({smoke_int}), đang trong thời gian chờ cooldown ({remaining}s còn lại)."))

                    # Kích hoạt ngắt điện khẩn cấp
                    self.emergency_shutdown(client_cloud, client_local, node_id)

            except Exception: pass 

        client_cloud = mqtt.Client(client_id="django_core_cloud")
        client_cloud.username_pw_set(MQTT_USER, MQTT_PASS) 
        client_cloud.tls_set() 
        client_cloud.on_connect = on_connect_cloud
        client_cloud.on_message = on_message

        client_local = mqtt.Client(client_id="django_core_local")
        client_local.on_connect = on_connect_local
        client_local.on_message = on_message

        try:
            client_cloud.connect(MQTT_BROKER_CLOUD, MQTT_PORT_CLOUD, 60)
            client_cloud.loop_start()
            
            client_local.connect(MQTT_BROKER_LOCAL, MQTT_PORT_LOCAL, 60)
            client_local.loop_start()
            
            self.stdout.write(self.style.SUCCESS("Bắt đầu luồng nền Dual-Broker..."))

            while True:
                # Dọn dẹp rác mốc hẹn giờ định kỳ (chỉ dọn các mốc đã quá giờ dự kiến + 10 phút)
                now = timezone.localtime(timezone.now())
                expired_ids = []
                for timer in DeviceTimer.objects.all():
                    created_local = timezone.localtime(timer.created_at)
                    target_dt = created_local.replace(hour=timer.hour, minute=timer.minute, second=0, microsecond=0)
                    if target_dt <= created_local:
                        target_dt += timedelta(days=1)
                    if now >= target_dt + timedelta(minutes=10):
                        expired_ids.append(timer.id)

                if expired_ids:
                    DeviceTimer.objects.filter(id__in=expired_ids).delete()
                    self.stdout.write(self.style.WARNING(f"Đã dọn dẹp {len(expired_ids)} mốc hẹn giờ đã hết hạn."))

                # Dọn dẹp data cũ hơn 7 ngày
                seven_days_ago = timezone.now() - timedelta(days=7)
                old_data = NodeData.objects.filter(timestamp__lt=seven_days_ago)
                if old_data.exists():
                    old_count = old_data.count()
                    old_data.delete()
                    self.stdout.write(self.style.SUCCESS(f"Đã dọn dẹp {old_count} bản ghi dữ liệu rác."))

                time.sleep(60) 

        except KeyboardInterrupt:
            client_cloud.loop_stop()
            client_local.loop_stop()