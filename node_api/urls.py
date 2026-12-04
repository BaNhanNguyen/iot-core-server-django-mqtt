from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    # Các URL cho Giao diện Web
    path('login/', auth_views.LoginView.as_view(template_name='node_api/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='login'), name='logout'),
    
    # URL MỚI: Đăng nhập cho khách
    path('guest-login/', views.guest_login_view, name='guest_login'), 
    
    path('', views.home_dashboard, name='home'),
    path('node/<str:node_id>/', views.node_detail, name='node_detail'),
    
    # URL cho API nhận data qua HTTP
    path('data/', views.receive_data, name='receive_data'),
    path('node/<str:node_id>/control/', views.control_device, name='control_device'),
    path('node/<str:node_id>/timer/set/', views.set_timer, name='set_timer'),
    path('timer/delete/<int:timer_id>/', views.delete_timer, name='delete_timer'),
    
    path('ota/', views.ota_dashboard, name='ota_dashboard'),
    path('ota/delete/<int:fw_id>/', views.delete_firmware, name='delete_firmware'),
    
    path('node/<str:node_id>/data/', views.get_node_data, name='get_node_data'),
]