from celery import shared_task
from django.utils.timezone import now
from django.core.cache import cache
import logging
import time

from .queues import QueueManager
from .cache import CacheManager
from .huggingface_client import HuggingFaceClient
from .monitoring import MonitoringManager
from . import models

logger = logging.getLogger(__name__)


class IngestorTask:
    """Background tasks for data ingestion"""
    
    @shared_task(bind=True, max_retries=3)
    def process_ingestion_queue(self):
        """Consume from ingestion queue and save to database"""
        hf_client = HuggingFaceClient()
        
        while True:
            # Non-blocking get with timeout
            data = QueueManager.get_from_ingestion_queue(timeout=1)
            
            if not data:
                break
            
            try:
                # Save to Supabase
                self._save_to_database(data)
                
                # Cache the sensor data
                user_id = data.get('u_id')
                if user_id:
                    CacheManager.cache_sensor_data(user_id, data)
                
                # Check if we should queue for inference
                if self._should_run_inference(data):
                    aggregated_data = self._aggregate_sensor_data(data)
                    
                    # Check for duplicate data (deduplication)
                    if not CacheManager.should_deduplicate(
                        user_id,
                        aggregated_data['ecg_avg'],
                        aggregated_data['gsr_avg'],
                        aggregated_data['tmp']
                    ):
                        QueueManager.add_to_inference_queue(aggregated_data)
                
                MonitoringManager.record_metric('ingestion:success', 1)
                
            except Exception as e:
                logger.error(f"Error processing ingestion queue: {e}")
                MonitoringManager.record_metric('ingestion:error', 1)
                if self.request.retries < self.max_retries:
                    self.retry(exc=e, countdown=5)
    
    @staticmethod
    def _save_to_database(data: dict) -> bool:
        """Save sensor data to Supabase"""
        try:
            models.sensordata.objects.using('default').create(text=data)
            models.sensordata.objects.using('current_session').create(text=data)
            
            start_time = time.time()
            db_latency = int((time.time() - start_time) * 1000)
            MonitoringManager.record_metric('db:write_latency_ms', db_latency)
            
            return True
        except Exception as e:
            logger.error(f"Database save error: {e}")
            return False
    
    @staticmethod
    def _should_run_inference(data: dict) -> bool:
        """Determine if we should run inference on this data"""
        # Only run if we have all required fields
        required_fields = ['u_id', 'ecg', 'gsr', 'tmp']
        return all(field in data for field in required_fields)
    
    @staticmethod
    def _aggregate_sensor_data(data: dict) -> dict:
        """Aggregate sensor readings (could be multiple readings per inference)"""
        return {
            'u_id': data.get('u_id'),
            'ecg_avg': float(data.get('ecg', 0)),
            'gsr_avg': float(data.get('gsr', 0)),
            'tmp': float(data.get('tmp', 0)),
            'timestamp': data.get('ingestion_timestamp', now().isoformat())
        }


class InferenceTask:
    """Background tasks for ML inference"""
    
    @shared_task(bind=True, max_retries=2)
    def process_inference_queue(self):
        """Consume from inference queue and call HuggingFace API"""
        hf_client = HuggingFaceClient()
        
        while True:
            data = QueueManager.get_from_inference_queue(timeout=1)
            
            if not data:
                break
            
            try:
                start_time = time.time()
                
                # Call HuggingFace API
                result = hf_client.call_inference(
                    data['ecg_avg'],
                    data['gsr_avg'],
                    data['tmp']
                )
                
                if result:
                    api_latency = result.get('latency_ms', 0)
                    MonitoringManager.record_metric('inference:api_latency_ms', api_latency)
                    
                    # Add user info to result
                    result['u_id'] = data['u_id']
                    
                    # Cache the prediction
                    CacheManager.cache_prediction(data['u_id'], result)
                    
                    # Queue for broadcast
                    QueueManager.add_to_broadcast_queue(result)
                    
                    MonitoringManager.record_metric('inference:success', 1)
                    logger.info(f"Inference completed for {data['u_id']}: {result}")
                else:
                    MonitoringManager.record_metric('inference:fail', 1)
                    logger.error(f"Inference returned None for {data['u_id']}")
            
            except Exception as e:
                logger.error(f"Error processing inference queue: {e}")
                MonitoringManager.record_metric('inference:error', 1)
                if self.request.retries < self.max_retries:
                    self.retry(exc=e, countdown=10)


class BroadcastTask:
    """Background tasks for real-time broadcast"""
    
    @shared_task(bind=True)
    def process_broadcast_queue(self):
        """Consume from broadcast queue and prepare for WebSocket broadcast"""
        while True:
            data = QueueManager.get_from_broadcast_queue(timeout=1)
            
            if not data:
                break
            
            try:
                # Store in temporary cache for WebSocket consumers to pick up
                cache_key = f"broadcast:latest:{data.get('u_id')}"
                cache.set(cache_key, data, timeout=60)
                
                MonitoringManager.record_metric('broadcast:queued', 1)
                logger.debug(f"Broadcast queued for {data.get('u_id')}")
            
            except Exception as e:
                logger.error(f"Error processing broadcast queue: {e}")
                MonitoringManager.record_metric('broadcast:error', 1)


# Periodic tasks for queue monitoring
@shared_task
def monitor_queue_health():
    """Periodically check queue health and alert if needed"""
    queue_depths = QueueManager.get_all_queue_depths()
    
    MonitoringManager.record_metric('queue:ingestion_depth', queue_depths['ingestion'])
    MonitoringManager.record_metric('queue:inference_depth', queue_depths['inference'])
    MonitoringManager.record_metric('queue:broadcast_depth', queue_depths['broadcast'])
    
    # Alert if queues getting too deep
    if queue_depths['ingestion'] > 1000:
        logger.warning(f"High ingestion queue depth: {queue_depths['ingestion']}")
        MonitoringManager.record_metric('alert:high_ingestion_queue', 1)
    
    if queue_depths['inference'] > 500:
        logger.warning(f"High inference queue depth: {queue_depths['inference']}")
        MonitoringManager.record_metric('alert:high_inference_queue', 1)


@shared_task
def record_cache_stats():
    """Periodically record cache hit/miss stats"""
    stats = CacheManager.get_cache_stats()
    
    for key, value in stats.items():
        MonitoringManager.record_metric(f'cache:{key}', value)
