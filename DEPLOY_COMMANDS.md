# 🚀 Production Deployment Checklist & Commands

## Pre-Deployment: External Services (Do This First)

### ✅ 1. Create Supabase Database
```bash
# 1. Go to https://supabase.com
# 2. Create account → New project
# 3. Wait for project to initialize (2-3 min)
# 4. Go to "Settings" → "Database"
# 5. Copy these values to your notes:

SUPABASE_DB_HOST = db.xxxxx.supabase.co
SUPABASE_DB_USER = postgres
SUPABASE_DB_PASSWORD = your_password_here (save this!)
SUPABASE_DB_NAME = postgres
```

### ✅ 2. Create Redis Cloud Instance
```bash
# 1. Go to https://redis.com/try-free
# 2. Sign up → Create database
# 3. Select region closest to you
# 4. Copy connection string:

REDIS_URL = redis://default:password@host:port:database
# Example: redis://default:abc123@redis-cloud.com:12345:0
```

### ✅ 3. Get HuggingFace API Key
```bash
# 1. Go to https://huggingface.co
# 2. Sign up/Login
# 3. Settings → Access Tokens
# 4. Create new token (read permission)
# 5. Copy token:

HF_API_KEY = hf_xxxxxxxxxxxxxxxxxxxxxxxx

# 6. Find your model ID (or use 'gpt2' for testing):
HF_MODEL_ID = your-model-id-here
```

---

## Step 1: Prepare Your Code

### Create Production Configuration
```bash
cd /home/ishanpathak/Desktop/StressDetectionMiddleware/ESP8266-WS-Testing

# Create .env.production file
cat > .env.production << 'EOF'
# Django Settings
DEBUG=False
SECRET_KEY=$(python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())")
ALLOWED_HOSTS=your-domain.com,your-ip-address

# Database (Supabase)
SUPABASE_DB_HOST=db.xxxxx.supabase.co
SUPABASE_DB_USER=postgres
SUPABASE_DB_PASSWORD=your_password_from_supabase
SUPABASE_DB_NAME=postgres
SUPABASE_DB_PORT=5432

# Redis
REDIS_URL=redis://default:password@host:port

# HuggingFace API
HF_API_KEY=hf_your_api_key_from_huggingface
HF_MODEL_ID=gpt2

# Celery
CELERY_BROKER_URL=redis://default:password@host:port
CELERY_RESULT_BACKEND=redis://default:password@host:port
EOF

# ⚠️ NEVER commit this file!
echo ".env.production" >> .gitignore
git add .gitignore
git commit -m "Exclude production env from git"
```

### Test Locally with Production Settings
```bash
# Copy to .env for testing
cp .env.production .env

# Test database connection
python manage.py dbshell
# You should see: psql (XX.X)

# Test Redis connection
python -c "import redis; r = redis.from_url('$REDIS_URL'); print(r.ping())"
# You should see: True

# Test HuggingFace connection
python -c "
import requests
headers = {'Authorization': f'Bearer ' + '$HF_API_KEY'}
r = requests.get('https://huggingface.co/api/users/@me', headers=headers)
print('HF Auth OK' if r.status_code == 200 else 'HF Auth Failed')
"

# Run migrations
python manage.py migrate

# Create superuser
python manage.py createsuperuser

# Exit
```

---

## Step 2: Choose Hosting & Deploy

### Option A: DigitalOcean (Easiest, $12/month)

```bash
# 1. Create account at https://digitalocean.com
# 2. Create new Droplet:
#    - Image: Ubuntu 22.04
#    - Plan: Basic ($12/month, 1GB RAM)
#    - Region: Closest to you

# 3. Get IP address from DigitalOcean console

# 4. SSH to your droplet
ssh root@your-droplet-ip

# 5. Update system
apt update && apt upgrade -y

# 6. Install Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sh get-docker.sh
apt install docker-compose -y

# 7. Clone repository
git clone https://github.com/Ishan1923/ESP8266-WS-Testing
cd ESP8266-WS-Testing

# 8. Copy .env.production
# (Use scp to copy from local machine)
# From your local machine:
scp .env.production root@your-droplet-ip:~/ESP8266-WS-Testing/.env

# 9. Start services
docker-compose up -d

# 10. Check logs
docker-compose logs -f web

# 11. Run migrations
docker-compose exec web python manage.py migrate

# 12. Create superuser
docker-compose exec web python manage.py createsuperuser

# ✅ DONE! Your backend is live!
# Access at: http://your-droplet-ip:8000
```

### Option B: Azure (Professional, $50+/month)

```bash
# 1. Create Azure account at https://azure.com

# 2. Follow Step 1-5 in HOSTING_SETUP.md (creates PostgreSQL, Redis, App Service)

# 3. Deploy code
git remote add azure <your-azure-git-url>
git push azure main

# 4. Configure environment variables in Azure portal

# 5. Run migrations via console

# Verify at: https://your-domain.azurewebsites.net
```

### Option C: Run Locally (Testing Only)

```bash
# 1. Start Docker containers for dependencies
docker run -d -p 5432:5432 --name postgres \
  -e POSTGRES_PASSWORD=localpass \
  postgres:15-alpine

docker run -d -p 6379:6379 --name redis \
  redis:7-alpine

# 2. Copy .env.production to .env
cp .env.production .env

# 3. Update .env with local services
sed -i 's/SUPABASE_DB_HOST=.*/SUPABASE_DB_HOST=localhost/' .env
sed -i 's/REDIS_URL=.*/REDIS_URL=redis:\/\/localhost:6379\/0/' .env

# 4. Run migrations
python manage.py migrate

# 5. Start server (in terminal 1)
python manage.py runserver 0.0.0.0:8000

# 6. Start Celery worker (in terminal 2)
celery -A esp8266project worker -l info

# 7. Start Celery beat (in terminal 3)
celery -A esp8266project beat -l info

# 8. Access at http://localhost:8000
```

---

## Step 3: Post-Deployment Verification

### Verify Everything Works

```bash
# Via SSH or remote console:

# 1. Check backend is running
curl http://your-domain/api/queue-status/
# Should return: {"status": "ok", "queues": {...}}

# 2. Check monitoring dashboard
# Open in browser: http://your-domain/monitoring

# 3. Check database connection
docker-compose exec web python manage.py dbshell
# Should connect to Supabase

# 4. Check Celery workers
docker-compose exec web celery -A esp8266project inspect active
# Should show: ingestion, inference, broadcast workers

# 5. Check Redis
docker-compose exec redis redis-cli
> ping
# Should return: PONG

# 6. Check HuggingFace API
docker-compose logs celery_worker_inference | tail -20
# Look for: "HF API call successful"
```

---

## Step 4: Configure Domain (Optional but Recommended)

### Get a Domain
```bash
# 1. Buy domain from:
#    - Namecheap.com (~$1-5/year)
#    - Godaddy.com (~$8-12/year)
#    - Your preferred registrar

# Example: myapp.com

# 2. Point to your server IP:
#    - DigitalOcean: Go to Networking → Add DNS
#    - Or: Update A record to your server IP
```

### Enable HTTPS (Free with Cloudflare)

```bash
# 1. Create Cloudflare account at https://cloudflare.com
# 2. Add site → myapp.com
# 3. Update nameservers at domain registrar
# 4. Wait 15 minutes for DNS propagation
# 5. In Cloudflare: SSL/TLS → Full
# 6. Your site now has FREE SSL!

# Your site is now: https://myapp.com
```

### Configure Django for HTTPS

```bash
# Update .env:
ALLOWED_HOSTS=myapp.com,www.myapp.com

# Add to settings.py:
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
HSTS_SECONDS = 31536000

# Restart:
docker-compose restart web
```

---

## Step 5: Setup Monitoring & Backups

### Enable Automatic Backups

**Supabase (Automatic):**
```bash
# Supabase automatically backs up your database daily
# Go to: Project Settings → Backups
# You can restore from any previous backup
```

**Redis Cloud (Automatic):**
```bash
# Redis Cloud has automatic backups every hour
# Stored for 7 days
```

### Setup Alerts

**Monitor Queue Depths (Check Daily):**
```bash
# Visit: https://your-domain/monitoring
# Watch: Ingestion Queue, Inference Queue depths
# If Inference Queue > 500, scale up Celery workers!
```

**Monitor API Latency:**
```bash
# Visit: https://your-domain/monitoring
# Check: "Avg API Latency" chart
# Target: < 2000ms
```

---

## Step 6: ESP32 Configuration

### Update Arduino Code
```cpp
// In your Arduino ESP32 code:

const char* ws_host = "your-domain.com";  // Replace with your domain or IP
const int ws_port = 80;                   // 80 for http, 443 for https
const char* ws_path = "/ws";              // Keep as /ws

// Send data in the frontend
{
  "u_id": "user-unique-id",
  "ecg": 85,
  "gsr": 350,
  "tmp": 37.2
}
```

### Test ESP32 Connection
```bash
# From your server, test if ESP32 can connect:
nc -zv your-domain 80
# Should return: Connection successful

# Monitor incoming data:
docker-compose logs web | grep "Received"
# Should see messages as ESP32 sends data
```

---

## 🚨 Troubleshooting Commands

### Service Won't Start
```bash
# View detailed logs
docker-compose logs web --tail=50

# Restart specific service
docker-compose restart web

# Restart all services
docker-compose restart
```

### Database Connection Failed
```bash
# Test connection directly
PGPASSWORD=your_password psql \
  -h db.xxxxx.supabase.co \
  -U postgres \
  -d postgres \
  -c "SELECT 1"

# Should return: 1
```

### Redis Connection Failed
```bash
# Test Redis
redis-cli -u "$REDIS_URL" ping
# Should return: PONG

# Check URL format
echo $REDIS_URL
# Should be: redis://default:password@host:port
```

### Celery Workers Not Processing
```bash
# Check if workers are running
docker-compose ps | grep celery

# Restart workers
docker-compose restart celery_worker_ingestion
docker-compose restart celery_worker_inference
docker-compose restart celery_worker_broadcast

# Check worker status
docker-compose exec web celery -A esp8266project inspect active
```

### High Queue Depth
```bash
# Scale up inference workers to 3
docker-compose up -d --scale celery_worker_inference=3

# Monitor queue
watch curl http://localhost/api/queue-status/
```

---

## ✅ Production Checklist

- [ ] Supabase database created
- [ ] Redis Cloud instance created
- [ ] HuggingFace API key obtained
- [ ] .env.production configured
- [ ] Code tested locally
- [ ] Server/VPS rented
- [ ] Code deployed
- [ ] Migrations run
- [ ] Celery workers running (3 types)
- [ ] Dashboard accessible
- [ ] WebSocket endpoint working
- [ ] Domain configured (optional)
- [ ] HTTPS enabled (optional)
- [ ] Backups enabled
- [ ] Monitoring checked
- [ ] ESP32 firmware updated

---

## 📊 Expected Costs (Monthly)

| Item | Cost |
|------|------|
| DigitalOcean Server | $12 |
| Supabase (free tier) | $0 |
| Redis Cloud (free tier) | $0 |
| HuggingFace API | $0 |
| Domain (optional) | $1 |
| **TOTAL** | **~$13/month** |

---

## 🎉 You're Live!

Your system is now running with:
- ✅ Real-time ESP32 data ingestion
- ✅ Distributed queue processing
- ✅ Stress detection via HuggingFace API
- ✅ Real-time monitoring dashboard
- ✅ Prediction broadcasting to frontend
- ✅ Automatic failover & scaling

**What to do next:**
1. Send test data from ESP32
2. Monitor dashboard: /monitoring
3. Check API: /api/metrics/api-calls
4. Scale up if needed

---

**Deployment Complete! 🚀**
