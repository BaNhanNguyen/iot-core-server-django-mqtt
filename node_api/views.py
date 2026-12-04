import secrets
import json
import paho.mqtt.publish as publish
import os
import ssl
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from .models import NodeDevice, NodeData, DeviceTimer
from .models import Firmware
from django.utils import timezone
from django.contrib.auth.models import User
from django.contrib.auth import login

# Cấu hình MQTT Cloud
MQTT_BROKER_CLOUD = "8713ea0e01c24435884b3579227c125e.s1.eu.hivemq.cloud"
MQTT_PORT_CLOUD = 8883
MQTT_USER = "admin"  
MQTT_PASS = "admin123"

# Cấu hình MQTT Local
MQTT_BROKER_LOCAL = "mosquitto" 
MQTT_PORT_LOCAL = 1883

mqtt_auth = {'username': MQTT_USER, 'password': MQTT_PASS}
mqtt_tls = {'tls_version': ssl.PROTOCOL_TLS}

# HÀM BẮN KÉP QoS 1
def publish_to_both(topic, payload):
    try:
        publish.single(topic, payload=payload, hostname=MQTT_BROKER_CLOUD, 
                       port=MQTT_PORT_CLOUD, auth=mqtt_auth, tls=mqtt_tls, qos=1)
    except Exception as e:
        print(f"Cloud Pub Err: {e}")
        
    try:
        publish.single(topic, payload=payload, hostname=MQTT_BROKER_LOCAL, 
                       port=MQTT_PORT_LOCAL, qos=1)
    except Exception as e:
        print(f"Local Pub Err: {e}")

# HÀM MỚI: XỬ LÝ ĐĂNG NHẬP KHÁCH
def guest_login_view(request):
    user, created = User.objects.get_or_create(username='guest')
    if created:
        user.set_password(secrets.token_hex(8))
        user.is_superuser = False
        user.save()
    
    login(request, user)
    return redirect('home')

@login_required(login_url='/login/')
def home_dashboard(request):
    if request.method == 'POST':
        # BẢO MẬT BACKEND: Nếu là khách -> Chặn thực thi
        if not request.user.is_superuser:
            return redirect('home')
            
        action = request.POST.get('action', 'create')

        if action == 'delete':
            node_id = request.POST.get('node_id')
            NodeDevice.objects.filter(node_id=node_id).delete()
            return redirect('home')

        elif action == 'edit':
            node_id = request.POST.get('node_id')
            node = NodeDevice.objects.filter(node_id=node_id).first()
            if node:
                node.name = request.POST.get('node_name')
                node.location = request.POST.get('location')
                if request.POST.get('mqtt_topic'):
                    node.mqtt_topic = request.POST.get('mqtt_topic')
                node.save()
            return redirect('home')

        elif action == 'create':
            node_id = request.POST.get('node_id')
            if not node_id:
                node_id = f"NODE_{secrets.token_hex(3).upper()}"
            
            name = request.POST.get('node_name', f'Auto Node {node_id}')
            location = request.POST.get('location', 'Chưa xác định')
            mqtt_topic = request.POST.get('mqtt_topic', '')

            device, created = NodeDevice.objects.get_or_create(node_id=node_id)
            device.name = name
            device.location = location
            if mqtt_topic:
                device.mqtt_topic = mqtt_topic
            device.save()
            
            return redirect('home')

    nodes = NodeDevice.objects.all().order_by('-last_seen')
    return render(request, 'node_api/home.html', {'nodes': nodes})

@login_required(login_url='/login/')
def node_detail(request, node_id):
    node = get_object_or_404(NodeDevice, node_id=node_id)
    raw_data = NodeData.objects.filter(node=node).order_by('-timestamp')[:20]
    data_points = list(reversed(raw_data)) 
    
    timers = DeviceTimer.objects.filter(node=node).order_by('hour', 'minute')
    timers_data = list(timers.values('id', 'device_name', 'action', 'hour', 'minute'))
    timers_json = json.dumps(timers_data)
    
    return render(request, 'node_api/dashboard.html', {
        'node': node,
        'data_points': data_points,
        'timers_json': timers_json
    })

@login_required(login_url='/login/')
def set_timer(request, node_id):
    if request.method == 'POST':
        data = json.loads(request.body)
        device_name = data.get('device_name')
        action = int(data.get('action'))
        hour = int(data.get('hour'))
        minute = int(data.get('minute'))
        
        node = get_object_or_404(NodeDevice, node_id=node_id)
        timer = DeviceTimer.objects.create(node=node, device_name=device_name, action=action, hour=hour, minute=minute)
        
        payload = json.dumps({"timer_device": device_name, "timer_action": action, "hour": hour, "minute": minute})
        publish_to_both(f"factory/nodes/{node_id}/control", payload) 
        
        return JsonResponse({
            "status": "success", 
            "message": "Đã thêm lịch hẹn giờ mới!",
            "timer": {"id": timer.id, "device_name": device_name, "action": action, "hour": hour, "minute": minute}
        })
    return JsonResponse({"status": "error"}, status=400)

@login_required(login_url='/login/')
def delete_timer(request, timer_id):
    if request.method == 'POST':
        timer = get_object_or_404(DeviceTimer, id=timer_id)
        node_id = timer.node.node_id
        device_name = timer.device_name
        
        payload = json.dumps({"timer_device": device_name, "cancel_timer": True})
        publish_to_both(f"factory/nodes/{node_id}/control", payload) 
        
        timer.delete()
        return JsonResponse({"status": "success", "message": "Đã gỡ bỏ lịch hẹn giờ!"})
    return JsonResponse({"status": "error"}, status=400)

@login_required(login_url='/login/')
def control_device(request, node_id):
    if request.method == 'POST':
        data = json.loads(request.body)
        device_name = data.get('device_name')
        action = data.get('action')
        
        if device_name == "EMERGENCY":
            shutdown_payload = json.dumps({"relay_0": 0, "relay_1": 0, "mosfet_0": 0, "mosfet_1": 0})
            publish_to_both(f"factory/nodes/{node_id}/control", shutdown_payload) 
            
            for dev in ["relay_0", "relay_1", "mosfet_0", "mosfet_1"]:
                fake_timer = json.dumps({"timer_device": dev, "cancel_timer": True})
                publish_to_both(f"factory/nodes/{node_id}/control", fake_timer) 
            return JsonResponse({"status": "success", "message": "Đã kích hoạt DỪNG KHẨN CẤP!"})
        else:
            payload = json.dumps({device_name: int(action)})
            publish_to_both(f"factory/nodes/{node_id}/control", payload) 
            state_text = "BẬT" if int(action) == 1 else "TẮT"
            return JsonResponse({"status": "success", "message": f"Đã {state_text} thiết bị {device_name}."})
            
    return JsonResponse({"status": "error"}, status=400)

@login_required(login_url='/login/')
def ota_dashboard(request):
    server_host = request.get_host() 

    if request.method == 'POST':
        action = request.POST.get('action')
        
        if action == 'upload':
            version = request.POST.get('version')
            description = request.POST.get('description')
            bin_file = request.FILES.get('bin_file')
            
            if bin_file and version:
                Firmware.objects.create(version=version, description=description, file=bin_file)
                
        elif action == 'deploy':
            fw_id = request.POST.get('firmware_id')
            target_node = request.POST.get('target_node') 
            
            fw = Firmware.objects.get(id=fw_id)
            fw_url = f"http://{server_host}{fw.file.url}"
            
            payload = json.dumps({
                "command": "OTA_UPDATE",
                "version": fw.version,
                "url": fw_url
            })

            if target_node == "ALL":
                publish_to_both("factory/nodes/broadcast/control", payload) 
            else:
                publish_to_both(f"factory/nodes/{target_node}/control", payload) 
                
        return redirect('ota_dashboard')

    firmwares = Firmware.objects.all().order_by('-uploaded_at')
    nodes = NodeDevice.objects.all()
    return render(request, 'node_api/ota.html', {'firmwares': firmwares, 'nodes': nodes})

@login_required(login_url='/login/')
def delete_firmware(request, fw_id):
    if request.method == 'POST':
        fw = get_object_or_404(Firmware, id=fw_id)
        if fw.file and os.path.isfile(fw.file.path):
            os.remove(fw.file.path)
        fw.delete()
    return redirect('ota_dashboard')

@login_required(login_url='/login/')
def get_node_data(request, node_id):
    node = get_object_or_404(NodeDevice, node_id=node_id)
    raw_data = NodeData.objects.filter(node=node).order_by('-timestamp')[:20]
    data_points = list(reversed(raw_data))

    labels = [timezone.localtime(d.timestamp).strftime("%H:%M:%S %d/%m") for d in data_points]
    temps = [float(d.temperature or 0) for d in data_points]
    humids = [float(d.humidity or 0) for d in data_points]
    ext_adcs = [d.ext_adc for d in data_points]
    ext_digs = [d.ext_dig for d in data_points]
    smokes = [d.smoke for d in data_points]

    return JsonResponse({
        'labels': labels,
        'temperatures': temps,
        'humidities': humids,
        'ext_adcs': ext_adcs,
        'ext_digs': ext_digs,
        'smokes': smokes,
    })

@csrf_exempt
def receive_data(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            node_id = data.get('node_id')
            api_key = data.get('api_key')
            
            node_device = NodeDevice.objects.filter(node_id=node_id, api_key=api_key).first()
            if not node_device:
                return JsonResponse({"status": "error", "message": "Truy cập bị từ chối"}, status=403)
                
            node_device.save()
            temperature = data.get('temperature')
            humidity = data.get('humidity', 0)
            ext_adc = data.get('ext_adc')
            ext_dig = data.get('ext_dig')
            smoke = data.get('smoke')
            NodeData.objects.create(
                node=node_device,
                temperature=temperature,
                humidity=humidity,
                ext_adc=ext_adc,
                ext_dig=ext_dig,
                smoke=smoke
            )
            
            return JsonResponse({"status": "success"}, status=200)
        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)
    return JsonResponse({"status": "error", "message": "Only POST allowed"}, status=405)