from django.db import models
from django.utils import timezone
import secrets

class NodeDevice(models.Model):
    node_id = models.CharField(max_length=50, unique=True, primary_key=True)
    name = models.CharField(max_length=100, default="New Node")
    location = models.CharField(max_length=200, blank=True, null=True)
    
    api_key = models.CharField(max_length=64, blank=True, null=True)
    mqtt_topic = models.CharField(max_length=150, blank=True, null=True)
    
    # TRƯỜNG MỚI: Lưu loại kết nối (WiFi, Ethernet, ESP-NOW)
    connection_type = models.CharField(max_length=20, default="Offline")
    
    last_seen = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.api_key:
            self.api_key = secrets.token_hex(16)
        if not self.mqtt_topic:
            self.mqtt_topic = f"factory/nodes/{self.node_id}"
        super().save(*args, **kwargs)

    @property
    def is_online(self):
        now = timezone.now()
        delta = now - self.last_seen
        return delta.total_seconds() < 120

    def __str__(self):
        return f"{self.name} ({self.node_id})"

class NodeData(models.Model):
    node = models.ForeignKey(NodeDevice, on_delete=models.CASCADE, related_name='sensor_data')
    temperature = models.FloatField(null=True, blank=True)
    humidity = models.FloatField(null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)
    ext_adc = models.IntegerField(null=True, blank=True) # MỚI
    ext_dig = models.IntegerField(null=True, blank=True)
    smoke = models.IntegerField(null=True, blank=True) # Nồng độ khói MQ2

    def __str__(self):
        return f"Data from {self.node.node_id} at {self.timestamp}"

class DeviceTimer(models.Model):
    node = models.ForeignKey(NodeDevice, on_delete=models.CASCADE, related_name='timers')
    device_name = models.CharField(max_length=20) 
    action = models.IntegerField()                 
    hour = models.IntegerField()
    minute = models.IntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.device_name} - {self.hour:02d}:{self.minute:02d} ({'ON' if self.action==1 else 'OFF'})"
    
class Firmware(models.Model):
    version = models.CharField(max_length=50, unique=True, verbose_name="Phiên bản")
    file = models.FileField(upload_to='firmwares/', verbose_name="File .bin")
    description = models.TextField(blank=True, verbose_name="Ghi chú cập nhật")
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"v{self.version}"