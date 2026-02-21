import json
import redis
from django.conf import settings
from django.utils.timezone import now
from typing import Dict, Any, Optional
import logging
import hashlib

logger = logging.getLogger(__name__)

# Redis connection for cache
redis_cache = redis.from_url(settings.CACHES['default']['LOCATION'])


class CacheManager:
    """Manages caching for deduplication and fast lookups"""
    
    # Cache key prefixes
    CACHE_PREFIX_SENSOR = "cache:sensor"
    CACHE_PREFIX_PREDICTION = "cache:prediction"
    CACHE_PREFIX_USER_SESSION = "cache:session"
    CACHE_PREFIX_DEDUP = "cache:dedup"
    
    # TTLs in seconds
    SENSOR_CACHE_TTL = 60  # 1 minute
    PREDICTION_CACHE_TTL = 300  # 5 minutes
    SESSION_CACHE_TTL = 3600  # 1 hour
    DEDUP_CACHE_TTL = 60  # 1 minute (sliding window)
    
    @staticmethod
    def _make_key(*args) -> str:
        """Create a unique cache key"""
        return ":".join(str(a) for a in args)
    
    @staticmethod
    def cache_sensor_data(user_id: str, data: Dict[str, Any], ttl: int = SENSOR_CACHE_TTL) -> bool:
        """Cache raw sensor data with user_id key"""
        try:
            key = CacheManager._make_key(CacheManager.CACHE_PREFIX_SENSOR, user_id)
            redis_cache.setex(key, ttl, json.dumps(data))
            redis_cache.incr("metrics:cache:sensor_writes")
            return True
        except Exception as e:
            logger.error(f"Error caching sensor data: {e}")
            return False
    
    @staticmethod
    def get_cached_sensor_data(user_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve cached sensor data"""
        try:
            key = CacheManager._make_key(CacheManager.CACHE_PREFIX_SENSOR, user_id)
            data = redis_cache.get(key)
            if data:
                redis_cache.incr("metrics:cache:sensor_hits")
                return json.loads(data)
            redis_cache.incr("metrics:cache:sensor_misses")
            return None
        except Exception as e:
            logger.error(f"Error retrieving cached sensor data: {e}")
            return None
    
    @staticmethod
    def cache_prediction(user_id: str, prediction: Dict[str, Any], ttl: int = PREDICTION_CACHE_TTL) -> bool:
        """Cache ML prediction result"""
        try:
            key = CacheManager._make_key(CacheManager.CACHE_PREFIX_PREDICTION, user_id)
            redis_cache.setex(key, ttl, json.dumps(prediction))
            redis_cache.incr("metrics:cache:prediction_writes")
            return True
        except Exception as e:
            logger.error(f"Error caching prediction: {e}")
            return False
    
    @staticmethod
    def get_cached_prediction(user_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve latest cached prediction"""
        try:
            key = CacheManager._make_key(CacheManager.CACHE_PREFIX_PREDICTION, user_id)
            data = redis_cache.get(key)
            if data:
                redis_cache.incr("metrics:cache:prediction_hits")
                return json.loads(data)
            redis_cache.incr("metrics:cache:prediction_misses")
            return None
        except Exception as e:
            logger.error(f"Error retrieving cached prediction: {e}")
            return None
    
    @staticmethod
    def should_deduplicate(user_id: str, ecg_avg: float, gsr_avg: float, temp: float) -> bool:
        """Check if we should skip API call due to duplicate data"""
        try:
            # Create deterministic hash of sensor values (rounded to avoid float precision issues)
            sensor_hash = hashlib.md5(
                f"{user_id}:{round(ecg_avg, 1)}:{round(gsr_avg, 1)}:{round(temp, 1)}".encode()
            ).hexdigest()
            
            key = CacheManager._make_key(CacheManager.CACHE_PREFIX_DEDUP, sensor_hash)
            
            # If exists in Redis, it's a duplicate
            if redis_cache.exists(key):
                redis_cache.incr("metrics:cache:dedup_hits")
                return True
            
            # Add to dedup cache
            redis_cache.setex(key, CacheManager.DEDUP_CACHE_TTL, "1")
            redis_cache.incr("metrics:cache:dedup_misses")
            return False
        except Exception as e:
            logger.error(f"Error in deduplication check: {e}")
            return False  # On error, don't deduplicate (safer)
    
    @staticmethod
    def store_session_cache(user_id: str, session_data: Dict[str, Any], ttl: int = SESSION_CACHE_TTL) -> bool:
        """Cache user session data"""
        try:
            key = CacheManager._make_key(CacheManager.CACHE_PREFIX_USER_SESSION, user_id)
            redis_cache.setex(key, ttl, json.dumps(session_data))
            return True
        except Exception as e:
            logger.error(f"Error storing session cache: {e}")
            return False
    
    @staticmethod
    def get_session_cache(user_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve session data"""
        try:
            key = CacheManager._make_key(CacheManager.CACHE_PREFIX_USER_SESSION, user_id)
            data = redis_cache.get(key)
            if data:
                return json.loads(data)
            return None
        except Exception as e:
            logger.error(f"Error retrieving session cache: {e}")
            return None
    
    @staticmethod
    def get_cache_stats() -> Dict[str, int]:
        """Get cache hit/miss statistics"""
        try:
            stats = {
                "sensor_hits": int(redis_cache.get("metrics:cache:sensor_hits") or 0),
                "sensor_misses": int(redis_cache.get("metrics:cache:sensor_misses") or 0),
                "prediction_hits": int(redis_cache.get("metrics:cache:prediction_hits") or 0),
                "prediction_misses": int(redis_cache.get("metrics:cache:prediction_misses") or 0),
                "dedup_hits": int(redis_cache.get("metrics:cache:dedup_hits") or 0),
                "dedup_misses": int(redis_cache.get("metrics:cache:dedup_misses") or 0),
                "sensor_writes": int(redis_cache.get("metrics:cache:sensor_writes") or 0),
                "prediction_writes": int(redis_cache.get("metrics:cache:prediction_writes") or 0),
            }
            
            # Calculate hit rates
            sensor_total = stats["sensor_hits"] + stats["sensor_misses"]
            prediction_total = stats["prediction_hits"] + stats["prediction_misses"]
            dedup_total = stats["dedup_hits"] + stats["dedup_misses"]
            
            stats["sensor_hit_rate"] = round(stats["sensor_hits"] / sensor_total, 3) if sensor_total > 0 else 0
            stats["prediction_hit_rate"] = round(stats["prediction_hits"] / prediction_total, 3) if prediction_total > 0 else 0
            stats["dedup_hit_rate"] = round(stats["dedup_hits"] / dedup_total, 3) if dedup_total > 0 else 0
            
            return stats
        except Exception as e:
            logger.error(f"Error getting cache stats: {e}")
            return {}
    
    @staticmethod
    def clear_cache() -> bool:
        """Clear all cache entries"""
        try:
            redis_cache.flushdb()
            return True
        except Exception as e:
            logger.error(f"Error clearing cache: {e}")
            return False
