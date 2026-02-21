import json
from channels.generic.websocket import AsyncWebsocketConsumer
from asgiref.sync import sync_to_async
from django.core.cache import cache
from . import models
from .queues import QueueManager
from .monitoring import MonitoringManager
from .cache import CacheManager
import logging

logger = logging.getLogger(__name__)


class SensorConsumer(AsyncWebsocketConsumer):
    """WebSocket consumer for ESP32 sensor data streaming"""
    
    async def connect(self):
        logger.info("ESP32 Device Connected")
        await self.channel_layer.group_add("sensor_group", self.channel_name)
        await self.accept()
        MonitoringManager.record_metric("websocket:connections", 1)
    
    async def disconnect(self, close_code):
        logger.info("ESP32 Device Disconnected")
        await self.delete_from_curr_sess_db()
        await self.channel_layer.group_discard("sensor_group", self.channel_name)
        MonitoringManager.record_metric("websocket:disconnections", 1)
    
    async def receive(self, text_data):
        """Receive sensor data from ESP32"""
        try:
            data = json.loads(text_data)
            logger.debug(f"Received sensor data: {text_data}")
            MonitoringManager.record_metric("websocket:messages_received", 1)
            
            # Route to appropriate handler
            command = data.get("command")
            
            if command == "get_chart_data":
                await self._handle_get_chart_data()
            elif command == "delete_data":
                await self.delete_from_curr_sess_db()
                await self.send(text_data=json.dumps({"command": "delete_data", "status": "success"}))
            else:
                # Treat as sensor data
                await self._handle_sensor_data(data)
        
        except json.JSONDecodeError as e:
            logger.error(f"JSON decode error: {e}")
            await self.send(text_data=json.dumps({"error": "Invalid JSON"}))
            MonitoringManager.record_error("websocket", f"JSON decode error: {e}")
        
        except Exception as e:
            logger.error(f"Unexpected error in receive: {e}")
            MonitoringManager.record_error("websocket", str(e))
    
    async def _handle_sensor_data(self, data: dict):
        """Process incoming sensor data"""
        try:
            # Add timestamp and status
            data['status'] = 'received'
            data['recv_timestamp'] = str(json.dumps({'timestamp': str(__import__('django.utils.timezone', fromlist=['now']).now())}).split(':')[1])
            
            # Add to ingestion queue (non-blocking)
            QueueManager.add_to_ingestion_queue(data)
            
            # Cache the latest sensor data
            user_id = data.get('u_id')
            if user_id:
                CacheManager.cache_sensor_data(user_id, data)
            
            logger.info(f"Sensor data queued for {user_id}")
            
            # Send acknowledgment immediately
            await self.send(text_data=json.dumps({
                'status': 'queued',
                'u_id': user_id,
                'queue_depth': QueueManager.get_queue_depth(QueueManager.INGESTION_QUEUE)
            }))
            
            # Broadcast to monitoring dashboard
            await self.channel_layer.group_send(
                "monitoring_group",
                {
                    "type": "monitoring_update",
                    "data": {
                        "event": "sensor_data_received",
                        "u_id": user_id,
                        "ecg": data.get('ecg'),
                        "gsr": data.get('gsr'),
                        "tmp": data.get('tmp')
                    }
                }
            )
        
        except Exception as e:
            logger.error(f"Error handling sensor data: {e}")
            await self.send(text_data=json.dumps({"error": str(e)}))
            MonitoringManager.record_error("sensor_handling", str(e))
    
    async def _handle_get_chart_data(self):
        """Handle chart data request"""
        try:
            chart_data = await self.get_data()
            await self.send(text_data=json.dumps({
                "command": "get_chart_data",
                "data": chart_data
            }))
        except Exception as e:
            logger.error(f"Error getting chart data: {e}")
            await self.send(text_data=json.dumps({"error": str(e)}))
    
    async def save_to_db(self, data):
        """Save to database via Celery task"""
        await sync_to_async(models.sensordata.objects.using('default').create)(text=data)
        await sync_to_async(models.sensordata.objects.using('current_session').create)(text=data)
    
    async def delete_from_curr_sess_db(self):
        """Clear current session database"""
        await sync_to_async(
            lambda: models.sensordata.objects.using('current_session').all().delete()
        )()
    
    async def sensor_message(self, event):
        """Broadcast message to group"""
        text = event["text"]
        await self.send(text_data=json.dumps({"text": text}))
    
    async def get_data(self):
        """Get filtered sensor data"""
        raw_data = await sync_to_async(
            lambda: list(models.sensordata.objects.using('current_session').all().values('timestamp', 'text'))
        )()
        
        filtered_data = []
        for item in raw_data:
            text = item['text']
            # Extract ecg, gsr, tmp from sensor data
            ecg = text.get('ecg')
            gsr = text.get('gsr')
            tmp = text.get('tmp')
            
            if all(isinstance(v, (int, float)) for v in [ecg, gsr, tmp] if v is not None):
                filtered_data.append({
                    'timestamp': str(item['timestamp']),
                    'ecg': ecg,
                    'gsr': gsr,
                    'tmp': tmp,
                    'u_id': text.get('u_id')
                })
        
        return filtered_data


class PredictionConsumer(AsyncWebsocketConsumer):
    """WebSocket consumer for broadcasting predictions to frontend"""
    
    async def connect(self):
        logger.info("Frontend Connected for Predictions")
        self.user_id = self.scope['url_route']['kwargs'].get('user_id', 'all')
        await self.channel_layer.group_add(f"predictions_{self.user_id}", self.channel_name)
        await self.accept()
        MonitoringManager.record_metric("frontend:connections", 1)
    
    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(f"predictions_{self.user_id}", self.channel_name)
        MonitoringManager.record_metric("frontend:disconnections", 1)
    
    async def prediction_message(self, event):
        """Receive prediction and send to frontend"""
        prediction = event["prediction"]
        await self.send(text_data=json.dumps(prediction))
        MonitoringManager.record_metric("websocket:predictions_sent", 1)


class BroadcastBackgroundTask:
    """Background task to broadcast predictions from queue"""
    
    @staticmethod
    async def broadcast_predictions(channel_layer):
        """Continuously broadcast from broadcast queue to frontend"""
        import asyncio
        
        while True:
            try:
                # Get Latest broadcast data from cache
                broadcast_data = cache.get('broadcast:latest', None)
                
                if broadcast_data:
                    user_id = broadcast_data.get('u_id', 'all')
                    
                    # Send to specific user group
                    await channel_layer.group_send(
                        f"predictions_{user_id}",
                        {
                            "type": "prediction_message",
                            "prediction": broadcast_data
                        }
                    )
                    
                    # Also send to all predictions group
                    await channel_layer.group_send(
                        f"predictions_all",
                        {
                            "type": "prediction_message",
                            "prediction": broadcast_data
                        }
                    )
                    
                    MonitoringManager.record_metric("broadcast:predictions_sent", 1)
                
                await asyncio.sleep(0.5)  # Check every 500ms
            
            except Exception as e:
                logger.error(f"Error in broadcast task: {e}")
                await asyncio.sleep(5)
