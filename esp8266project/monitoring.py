import redis
import json
from django.conf import settings
from django.utils.timezone import now
from typing import Dict, Any, List
import logging
from collections import defaultdict
import time

logger = logging.getLogger(__name__)

# Redis connection for monitoring (separate from cache/queues)
redis_monitor = redis.from_url(settings.CELERY_BROKER_URL)


class MonitoringManager:
    """
    Non-blocking monitoring system that collects metrics
    Does not impact data flow - runs in separate Redis instance
    """
    
    # Metric keys
    METRICS_PREFIX = "metrics"
    LATENCY_PREFIX = "latency"
    ERROR_PREFIX = "errors"
    
    @staticmethod
    def record_metric(metric_name: str, value: float | int) -> bool:
        """
        Record a metric value (non-blocking)
        
        Args:
            metric_name: Name of the metric (e.g., 'inference:api_latency_ms')
            value: Metric value
        
        Returns:
            bool: Success status
        """
        try:
            key = f"{MonitoringManager.METRICS_PREFIX}:{metric_name}"
            
            # Store latest value
            redis_monitor.set(f"{key}:latest", value, ex=300)  # 5min TTL
            
            # Store in time series (keep last 60 entries)
            ts_key = f"{key}:timeseries"
            timestamp = now().timestamp()
            entry = json.dumps({"value": value, "timestamp": timestamp})
            redis_monitor.rpush(ts_key, entry)
            redis_monitor.ltrim(ts_key, -60, -1)  # Keep last 60
            redis_monitor.expire(ts_key, 3600)  # 1 hour TTL
            
            return True
        except Exception as e:
            logger.debug(f"Monitoring error (non-critical): {e}")
            return False
    
    @staticmethod
    def record_latency(operation: str, latency_ms: float) -> bool:
        """Record operation latency"""
        try:
            key = f"{MonitoringManager.LATENCY_PREFIX}:{operation}"
            
            # Store in sorted set by timestamp
            score = now().timestamp()
            redis_monitor.zadd(f"{key}:history", {str(latency_ms): score}, nx=True)
            redis_monitor.zremrangebyscore(f"{key}:history", 0, score - 3600)  # Keep 1hr
            
            # Calculate stats
            vals = [float(v) for v in redis_monitor.zrange(f"{key}:history", 0, -1)]
            if vals:
                stats = {
                    "min": min(vals),
                    "max": max(vals),
                    "avg": sum(vals) / len(vals),
                    "count": len(vals),
                    "timestamp": score
                }
                redis_monitor.set(f"{key}:stats", json.dumps(stats), ex=300)
            
            return True
        except Exception as e:
            logger.debug(f"Latency recording error: {e}")
            return False
    
    @staticmethod
    def record_error(error_type: str, error_message: str = "") -> bool:
        """Record error occurrence"""
        try:
            key = f"{MonitoringManager.ERROR_PREFIX}:{error_type}"
            
            entry = json.dumps({
                "message": error_message,
                "timestamp": now().isoformat()
            })
            
            redis_monitor.rpush(f"{key}:log", entry)
            redis_monitor.ltrim(f"{key}:log", -100, -1)  # Keep last 100 errors
            redis_monitor.incr(f"{key}:count")
            redis_monitor.expire(f"{key}:log", 3600)
            
            return True
        except Exception as e:
            logger.debug(f"Error recording failed: {e}")
            return False
    
    @staticmethod
    def get_current_metrics() -> Dict[str, Any]:
        """Get all current metrics snapshot"""
        try:
            metrics = {}
            
            # Get all metric keys
            pattern = f"{MonitoringManager.METRICS_PREFIX}:*:latest"
            keys = redis_monitor.keys(pattern)
            
            for key in keys:
                metric_name = key.decode().replace(f"{MonitoringManager.METRICS_PREFIX}:", "").replace(":latest", "")
                value = redis_monitor.get(key)
                if value:
                    try:
                        metrics[metric_name] = float(value)
                    except:
                        metrics[metric_name] = value.decode()
            
            return metrics
        except Exception as e:
            logger.error(f"Error getting metrics: {e}")
            return {}
    
    @staticmethod
    def get_latency_stats(operation: str) -> Dict[str, Any]:
        """Get latency statistics for an operation"""
        try:
            key = f"{MonitoringManager.LATENCY_PREFIX}:{operation}:stats"
            stats_json = redis_monitor.get(key)
            
            if stats_json:
                return json.loads(stats_json)
            return {}
        except Exception as e:
            logger.error(f"Error getting latency stats: {e}")
            return {}
    
    @staticmethod
    def get_error_log(error_type: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Get error log for a specific error type"""
        try:
            key = f"{MonitoringManager.ERROR_PREFIX}:{error_type}:log"
            entries = redis_monitor.lrange(key, -limit, -1)
            
            errors = []
            for entry in entries:
                try:
                    errors.append(json.loads(entry.decode()))
                except:
                    pass
            
            return errors
        except Exception as e:
            logger.error(f"Error getting error log: {e}")
            return []
    
    @staticmethod
    def get_error_count(error_type: str) -> int:
        """Get total error count for an error type"""
        try:
            key = f"{MonitoringManager.ERROR_PREFIX}:{error_type}:count"
            count = redis_monitor.get(key)
            return int(count) if count else 0
        except Exception as e:
            logger.error(f"Error getting error count: {e}")
            return 0
    
    @staticmethod
    def get_dashboard_data() -> Dict[str, Any]:
        """Get all data needed for monitoring dashboard"""
        try:
            from .queues import QueueManager
            from .cache import CacheManager
            
            queue_depths = QueueManager.get_all_queue_depths()
            cache_stats = CacheManager.get_cache_stats()
            metrics = MonitoringManager.get_current_metrics()
            
            # Calculate latency stats
            inference_latency = MonitoringManager.get_latency_stats('inference:api')
            db_latency = MonitoringManager.get_latency_stats('db:write')
            
            dashboard_data = {
                "timestamp": now().isoformat(),
                "queues": queue_depths,
                "cache": cache_stats,
                "metrics": metrics,
                "inference_latency": inference_latency,
                "db_latency": db_latency,
                "errors": {
                    "ingestion": MonitoringManager.get_error_count('ingestion'),
                    "inference": MonitoringManager.get_error_count('inference'),
                    "broadcast": MonitoringManager.get_error_count('broadcast'),
                    "database": MonitoringManager.get_error_count('database'),
                }
            }
            
            return dashboard_data
        except Exception as e:
            logger.error(f"Error getting dashboard data: {e}")
            return {}
    
    @staticmethod
    def get_metric_timeseries(metric_name: str, limit: int = 60) -> List[Dict[str, Any]]:
        """Get time series data for a metric"""
        try:
            key = f"{MonitoringManager.METRICS_PREFIX}:{metric_name}:timeseries"
            entries = redis_monitor.lrange(key, -limit, -1)
            
            timeseries = []
            for entry in entries:
                try:
                    timeseries.append(json.loads(entry.decode()))
                except:
                    pass
            
            return timeseries
        except Exception as e:
            logger.error(f"Error getting timeseries: {e}")
            return []
    
    @staticmethod
    def reset_metrics() -> bool:
        """Reset all metrics (for testing)"""
        try:
            keys = redis_monitor.keys(f"{MonitoringManager.METRICS_PREFIX}:*")
            keys.extend(redis_monitor.keys(f"{MonitoringManager.LATENCY_PREFIX}:*"))
            keys.extend(redis_monitor.keys(f"{MonitoringManager.ERROR_PREFIX}:*"))
            
            if keys:
                redis_monitor.delete(*keys)
            
            return True
        except Exception as e:
            logger.error(f"Error resetting metrics: {e}")
            return False
