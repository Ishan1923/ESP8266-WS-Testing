from django.urls import path
from . import consumers

websocket_urlpatterns = [
    # ESP32 sensor data ingestion
    path('ws', consumers.SensorConsumer.as_asgi()),
    
    # Frontend prediction streaming
    path('ws/predictions', consumers.PredictionConsumer.as_asgi()),
    path('ws/predictions/<str:user_id>', consumers.PredictionConsumer.as_asgi()),
    
    # Legacy path for compatibility
    path('ws/sensor-data/', consumers.SensorConsumer.as_asgi()),
]