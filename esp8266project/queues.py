import json
import redis
from django.conf import settings
from django.utils.timezone import now
from typing import Dict, Any
import logging

logger = logging.getLogger(__name__)

# Redis connection
redis_client = redis.from_url(settings.CELERY_BROKER_URL)


class QueueManager:
    """Manages three separate Redis-backed queues for data pipeline"""
    
    # Queue names
    INGESTION_QUEUE = "queue:ingestion"
    INFERENCE_QUEUE = "queue:inference"
    BROADCAST_QUEUE = "queue:broadcast"
    MONITORING_QUEUE = "queue:monitoring"
    
    @staticmethod
    def add_to_ingestion_queue(data: Dict[str, Any]) -> bool:
        """Add raw sensor data to ingestion queue"""
        try:
            payload = {
                **data,
                "ingestion_timestamp": now().isoformat(),
                "status": "pending"
            }
            redis_client.rpush(QueueManager.INGESTION_QUEUE, json.dumps(payload))
            redis_client.incr("metrics:ingestion:total")
            return True
        except Exception as e:
            logger.error(f"Error adding to ingestion queue: {e}")
            redis_client.incr("metrics:ingestion:errors")
            return False
    
    @staticmethod
    def get_from_ingestion_queue(timeout: int = 1) -> Dict[str, Any] | None:
        """Pop from ingestion queue (blocking)"""
        try:
            result = redis_client.blpop(QueueManager.INGESTION_QUEUE, timeout=timeout)
            if result:
                return json.loads(result[1].decode())
            return None
        except Exception as e:
            logger.error(f"Error reading from ingestion queue: {e}")
            return None
    
    @staticmethod
    def add_to_inference_queue(data: Dict[str, Any]) -> bool:
        """Add aggregated sensor data to inference queue"""
        try:
            payload = {
                **data,
                "inference_timestamp": now().isoformat(),
                "status": "pending"
            }
            redis_client.rpush(QueueManager.INFERENCE_QUEUE, json.dumps(payload))
            redis_client.incr("metrics:inference:queued")
            return True
        except Exception as e:
            logger.error(f"Error adding to inference queue: {e}")
            return False
    
    @staticmethod
    def get_from_inference_queue(timeout: int = 1) -> Dict[str, Any] | None:
        """Pop from inference queue"""
        try:
            result = redis_client.blpop(QueueManager.INFERENCE_QUEUE, timeout=timeout)
            if result:
                redis_client.incr("metrics:inference:processed")
                return json.loads(result[1].decode())
            return None
        except Exception as e:
            logger.error(f"Error reading from inference queue: {e}")
            return None
    
    @staticmethod
    def add_to_broadcast_queue(data: Dict[str, Any]) -> bool:
        """Add prediction results to broadcast queue"""
        try:
            payload = {
                **data,
                "broadcast_timestamp": now().isoformat()
            }
            redis_client.rpush(QueueManager.BROADCAST_QUEUE, json.dumps(payload))
            redis_client.incr("metrics:broadcast:queued")
            return True
        except Exception as e:
            logger.error(f"Error adding to broadcast queue: {e}")
            return False
    
    @staticmethod
    def get_from_broadcast_queue(timeout: int = 1) -> Dict[str, Any] | None:
        """Pop from broadcast queue"""
        try:
            result = redis_client.blpop(QueueManager.BROADCAST_QUEUE, timeout=timeout)
            if result:
                redis_client.incr("metrics:broadcast:sent")
                return json.loads(result[1].decode())
            return None
        except Exception as e:
            logger.error(f"Error reading from broadcast queue: {e}")
            return None
    
    @staticmethod
    def add_to_monitoring_queue(metric_name: str, value: Any) -> bool:
        """Add monitoring metric (non-blocking, separate from data flow)"""
        try:
            payload = {
                "metric": metric_name,
                "value": value,
                "timestamp": now().isoformat()
            }
            redis_client.rpush(QueueManager.MONITORING_QUEUE, json.dumps(payload))
            return True
        except Exception as e:
            logger.debug(f"Monitoring queue error (non-critical): {e}")
            return False
    
    @staticmethod
    def get_queue_depth(queue_name: str) -> int:
        """Get current depth of a queue"""
        return redis_client.llen(queue_name)
    
    @staticmethod
    def get_all_queue_depths() -> Dict[str, int]:
        """Get depths of all queues"""
        return {
            "ingestion": QueueManager.get_queue_depth(QueueManager.INGESTION_QUEUE),
            "inference": QueueManager.get_queue_depth(QueueManager.INFERENCE_QUEUE),
            "broadcast": QueueManager.get_queue_depth(QueueManager.BROADCAST_QUEUE),
            "monitoring": QueueManager.get_queue_depth(QueueManager.MONITORING_QUEUE),
        }
    
    @staticmethod
    def clear_all_queues() -> bool:
        """Clear all queues (for testing)"""
        try:
            redis_client.delete(
                QueueManager.INGESTION_QUEUE,
                QueueManager.INFERENCE_QUEUE,
                QueueManager.BROADCAST_QUEUE,
                QueueManager.MONITORING_QUEUE
            )
            return True
        except Exception as e:
            logger.error(f"Error clearing queues: {e}")
            return False
