"""
URL configuration for esp8266project project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path
from . import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.Home, name='home'),
    path('api/sensordata/', views.recieve_sensor_data, name='sensordata'),
    
    # Monitoring and Dashboard
    path('monitoring/', views.monitoring_dashboard, name='monitoring_dashboard'),
    path('api/monitoring/', views.get_monitoring_data, name='monitoring_data'),
    path('api/queue-status/', views.get_queue_status, name='queue_status'),
    path('api/cache-stats/', views.get_cache_stats, name='cache_stats'),
    
    # Predictions and Sensor Data
    path('api/predictions/', views.get_predictions, name='all_predictions'),
    path('api/predictions/<str:user_id>/', views.get_predictions, name='user_predictions'),
    path('api/sensor-data/<str:user_id>/', views.get_sensor_data_stream, name='sensor_stream'),
    
    # API Metrics
    path('api/metrics/api-calls/', views.get_api_metrics, name='api_metrics'),
    
    # Maintenance
    path('api/admin/clear-queues/', views.clear_queues, name='clear_queues'),
]
