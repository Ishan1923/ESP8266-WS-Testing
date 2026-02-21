# API Reference & Testing Guide

## 📡 WebSocket Endpoints

### ESP32 → Backend (Sensor Data Ingestion)
```
URL: ws://your-domain:8000/ws
or: wss://your-domain/ws (with HTTPS)

Send Format:
{
  "u_id": "user123",
  "ecg": 85,
  "gsr": 350,
  "tmp": 37.2
}

Response (Immediate ACK):
{
  "status": "received",
  "timestamp": "2024-01-15T10:30:45.123Z",
  "queue_id": "queue-001"
}

Frequency: 20Hz (every 50ms)
Timeout: 30 seconds (auto-reconnect)
```

### Frontend → Backend (Monitoring WebSocket)
```
URL: ws://your-domain:8000/ws/monitoring

Subscription Types:
1. Real-time metrics
2. Queue depth changes
3. Error notifications
4. API latency updates

Response Format:
{
  "type": "metric",
  "metric_name": "api:latency",
  "value": 1350,
  "timestamp": "2024-01-15T10:30:45.123Z"
}

Update Frequency: Every 2 seconds
Connection Requirement: Separate from sensor stream
```

### Frontend → Backend (Predictions WebSocket)
```
URL: ws://your-domain:8000/ws/predictions

Subscribe:
{ "action": "subscribe", "user_id": "user123" }

Receive Predictions:
{
  "type": "prediction",
  "user_id": "user123",
  "stress_level": 0.75,
  "stress_label": "High Stress",
  "confidence": 0.92,
  "timestamp": "2024-01-15T10:30:45.123Z",
  "source": "huggingface"
}

Broadcast Rate: When inference completes
Expected Latency: 2-5 seconds from sensor data
```

---

## 🔌 REST API Endpoints

### Queue Status
```
GET /api/queue-status/

Response:
{
  "status": "ok",
  "queues": {
    "ingestion": 12,
    "inference": 5,
    "broadcast": 8,
    "monitoring": 2
  },
  "timestamp": "2024-01-15T10:30:45.123Z"
}

Response Time: < 100ms
Use For: Dashboard, alerting
```

### Get Monitoring Data
```
GET /api/monitoring/

Response:
{
  "timestamp": "2024-01-15T10:30:45.123Z",
  "api_metrics": {
    "avg_latency_ms": 1256,
    "success_rate": 0.98,
    "error_count": 2,
    "total_calls": 100
  },
  "queue_depths": {
    "ingestion": 12,
    "inference": 5,
    "broadcast": 8,
    "monitoring": 2
  },
  "cache_stats": {
    "hit_rate": 0.45,
    "dedup_prevented": 23,
    "entries": 156
  },
  "system": {
    "redis_connected": true,
    "database_ok": true,
    "celery_workers": 3
  }
}

Response Time: < 200ms
Update Frequency: Every 2 seconds (from browser)
```

### Get User Predictions
```
GET /api/predictions/<user_id>/

Query Parameters:
?limit=100      # Number of predictions (default: 50)
?offset=0       # Pagination offset
?since=2024-01-15T10:00:00Z  # ISO timestamp filter

Response:
{
  "count": 100,
  "next": "/api/predictions/user123/?limit=100&offset=100",
  "results": [
    {
      "id": 1,
      "user_id": "user123",
      "ecg_value": 85,
      "gsr_value": 350,
      "temperature": 37.2,
      "stress_level": 0.75,
      "confidence": 0.92,
      "stress_label": "High Stress",
      "api_latency_ms": 1256,
      "inference_source": "huggingface",
      "created_at": "2024-01-15T10:30:45.123Z"
    }
  ]
}

Response Time: < 500ms (cached)
Cache Duration: 5 minutes
Pagination Limit: 1000 items/page
```

### Get Sensor Data Stream
```
GET /api/sensor-data/<user_id>/

Query Parameters:
?limit=100
?offset=0
?since=2024-01-15T10:00:00Z
?resolution=raw|1s|5s  # Aggregation level

Response:
{
  "count": 5034,
  "resolution": "raw",
  "results": [
    {
      "id": 1,
      "user_id": "user123",
      "ecg_value": 85,
      "gsr_value": 350,
      "temperature": 37.2,
      "received_at": "2024-01-15T10:30:45.123Z"
    }
  ]
}

Response Time: < 1000ms
Default Limit: 100 (max: 10000)
Date Range: Last 30 days by default
```

### Get API Metrics
```
GET /api/metrics/api-calls/

Query Parameters:
?user_id=user123
?since=2024-01-15T10:00:00Z
?until=2024-01-15T11:00:00Z

Response:
{
  "total_calls": 500,
  "successful": 490,
  "failed": 10,
  "success_rate": 0.98,
  "avg_latency_ms": 1256,
  "min_latency_ms": 320,
  "max_latency_ms": 5200,
  "calls_by_hour": [
    { "hour": "2024-01-15T10:00:00Z", "count": 50, "avg_latency": 1250 }
  ]
}

Response Time: < 200ms
Aggregation: By hour by default
Date Range: Last 24 hours by default
```

### Get Cache Stats
```
GET /api/cache-stats/

Response:
{
  "total_hits": 450,
  "total_misses": 100,
  "hit_rate": 0.8182,
  "cache_entries": 156,
  "dedup_prevented": 45,
  "memory_used_mb": 12.5,
  "ttl_sensor_s": 60,
  "ttl_prediction_s": 300,
  "ttl_dedup_s": 60
}

Response Time: < 50ms
Update Frequency: Every 30 seconds
Memory Estimate: ~100KB per 1000 entries
```

### Clear Queues (Admin Only)
```
POST /api/admin/clear-queues/

Headers:
Authorization: Bearer <admin-token>

Query Parameters:
?queue=ingestion  # Clear specific queue
?queue=all        # Clear all queues (default)

Response:
{
  "status": "success",
  "cleared": {
    "ingestion": 12,
    "inference": 5,
    "broadcast": 8
  },
  "timestamp": "2024-01-15T10:30:45.123Z"
}

Response Time: < 100ms
Requires: Django superuser login
Use Case: Emergency recovery, testing
```

---

## 🧪 Testing Commands

### Test WebSocket Connection (ESP32 Simulator)
```bash
# Install WebSocket client
pip install websocket-client

# Create test script: test_esp32.py
cat > test_esp32.py << 'EOF'
import websocket
import json
import time

def on_open(ws):
    print("Connected!")
    data = {
        "u_id": "test-user",
        "ecg": 85,
        "gsr": 350,
        "tmp": 37.2
    }
    ws.send(json.dumps(data))
    print(f"Sent: {data}")

def on_message(ws, message):
    print(f"Received: {message}")

def on_close(ws, close_status_code, close_msg):
    print("Connection closed")

def on_error(ws, error):
    print(f"Error: {error}")

ws = websocket.WebSocketApp(
    "ws://localhost:8000/ws",
    on_open=on_open,
    on_message=on_message,
    on_close=on_close,
    on_error=on_error
)

ws.run_forever()
EOF

python test_esp32.py
```

### Test REST API Endpoints
```bash
# Queue status
curl http://localhost:8000/api/queue-status/

# Monitoring data
curl http://localhost:8000/api/monitoring/

# User predictions
curl http://localhost:8000/api/predictions/test-user/

# Sensor data
curl http://localhost:8000/api/sensor-data/test-user/

# API metrics
curl http://localhost:8000/api/metrics/api-calls/?user_id=test-user

# Cache stats
curl http://localhost:8000/api/cache-stats/
```

### Test HuggingFace Integration
```bash
# Check API key validity
curl -H "Authorization: Bearer $HF_API_KEY" \
  https://huggingface.co/api/users/@me

# Test inference endpoint (if public model)
curl -X POST \
  -H "Authorization: Bearer $HF_API_KEY" \
  https://api-inference.huggingface.co/models/gpt2 \
  -d '{"inputs": "Hello"}' \
  -H "Content-Type: application/json"
```

### Test Database Connection
```bash
# PostgreSQL direct connection
PGPASSWORD=$SUPABASE_DB_PASSWORD psql \
  -h $SUPABASE_DB_HOST \
  -U postgres \
  -d postgres \
  -c "SELECT COUNT(*) FROM esp8266project_stresspredi"

# Django ORM connection
python manage.py shell
>>> from esp8266project.models import SensorData
>>> SensorData.objects.count()
```

### Test Redis Connection
```bash
# Direct Redis connection
redis-cli -u "$REDIS_URL" ping
# Response: PONG

# Check queue depths
redis-cli -u "$REDIS_URL" LLEN queue:ingestion
redis-cli -u "$REDIS_URL" LLEN queue:inference

# Monitor live
redis-cli -u "$REDIS_URL" MONITOR
```

### Test Celery Workers
```bash
# View active tasks
celery -A esp8266project inspect active

# View registered tasks
celery -A esp8266project inspect registered

# Check worker stats
celery -A esp8266project inspect stats

# Send test task
celery -A esp8266project send_task 'esp8266project.celery_tasks.test_task' \
  --args='["test_message"]'
```

---

## 📊 Performance Targets

| Metric | Target | Alert Threshold |
|--------|--------|-----------------|
| Sensor ingestion ACK | < 50ms | > 100ms |
| API latency (HF) | 1000-2000ms | > 5000ms |
| Queue processing rate | > 100 items/s | < 50 items/s |
| Cache hit rate | > 40% | < 20% |
| Success rate (API) | > 95% | < 90% |
| P99 latency | < 5000ms | > 10000ms |
| Error rate | < 5% | > 10% |

---

## 🔐 Authentication

### WebSocket Authentication (Optional)
```javascript
// For production, add token to WebSocket URL
const token = getAuthToken();
const url = `ws://localhost:8000/ws?token=${token}`;
const ws = new WebSocket(url);
```

### REST API Authentication
```bash
# Add to .env:
USE_API_TOKEN=true
API_TOKEN=your-secret-token-here

# Include in requests:
curl -H "Authorization: Bearer your-secret-token-here" \
  http://localhost:8000/api/queue-status/
```

### Django Admin
```
URL: http://your-domain/admin
Username: (created during setup)
Password: (created during setup)

View:
- Sensor readings
- Stress predictions
- Queue metrics
- API call analytics
```

---

## ⚠️ Rate Limiting (Planned)

Currently disabled, but can add by installing `django-ratelimit`:

```bash
pip install django-ratelimit
```

Future limits (per minute):
- WebSocket: 1200 connections/min per user (20Hz)
- REST API: 100 requests/min per IP
- Admin panel: 60 requests/min per user

---

## 📝 Example: Full Data Flow

```
1. ESP32 sends sensor data (20Hz)
   POST /ws: {"u_id": "user123", "ecg": 85, "gsr": 350, "tmp": 37.2}
   
2. Server ACK (< 50ms)
   RESPONSE: {"status": "received"}
   
3. Data queued to ingestion (0ms)
   Redis: LPUSH queue:ingestion <data>
   
4. Ingestion worker processes (50-100ms)
   - Save to PostgreSQL
   - Queue to inference
   
5. Inference worker processes (1000-2000ms)
   - Check cache for duplicate
   - Call HuggingFace API
   - Get stress_level (0.75)
   - Save to database
   - Queue to broadcast
   
6. Broadcast worker processes (< 50ms)
   - Send WebSocket to frontend
   - Frontend updates chart
   
7. Monitoring worker (0ms)
   - Record latency, success
   - Update dashboard metrics

Total End-to-End: ~1100-2200ms
```

---

## 🆘 Common Error Codes

| Code | Meaning | Fix |
|------|---------|-----|
| 101 | WebSocket handshake error | Check URL, ensure CORS enabled |
| 400 | Bad JSON format | Validate JSON with: `python -m json.tool` |
| 401 | Unauthorized | Check API token in .env |
| 404 | Endpoint not found | Verify URL path, check django.urls |
| 500 | Server error | Check logs: `docker-compose logs web` |
| 502 | Bad gateway | Redis/Celery not running, restart services |
| 503 | Service unavailable | Wait for services to initialize (30s) |

---

**Version:** 1.0  
**Last Updated:** 2024-01-15  
**For Issues:** Check DEPLOYMENT_GUIDE.md or TROUBLESHOOTING.md

