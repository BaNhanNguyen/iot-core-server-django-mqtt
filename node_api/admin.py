from django.contrib import admin
from .models import NodeDevice, NodeData

# Đăng ký 2 bảng này lên trang Admin
admin.site.register(NodeDevice)
admin.site.register(NodeData)