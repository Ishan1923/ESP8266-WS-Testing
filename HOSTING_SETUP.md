# 🖥️ Hosting & Infrastructure Setup Guide

## Overview: What You Need to Deploy

Your system has **3 main components** that need hosting:

```
┌─────────────┐     ┌──────────────┐     ┌─────────────────┐
│  ESP32      │────▶│  Django Back │────▶│  Supabase DB    │
│  Device     │     │  end Server  │     │  (PostgreSQL)   │
└─────────────┘     └──────────────┘     └─────────────────┘
                           │
                           ├──▶ Redis Cache/Queue
                           │
                           ├──▶ Celery Workers
                           │
                           └──▶ Monitoring Dashboard
                           
                    ┌─────────────────┐
                    │ HuggingFace API │
                    │  (Inference)    │
                    └─────────────────┘
```

---

## 📋 Hosting Checklist

### Phase 1: Choose Your Platform ⭐

**Option A: Azure (Recommended for AWS/Azure users)**
- App Service (Django backend)
- Azure Database for PostgreSQL (replaces Supabase)
- Azure Cache for Redis
- Storage account (static files)

**Option B: AWS (Similar to Azure)**
- EC2 or Elastic Beanstalk (Django)
- RDS PostgreSQL (database)
- ElastiCache Redis (cache/queue)
- S3 (static files)

**Option C: Vercel (Simpler, serverless)**
- Vercel Functions (Django via serverless)
- Supabase (PostgreSQL)
- Redis Cloud (free tier)
- Vercel (static files)

**Option D: VPS (Most Control)**
- Linode, DigitalOcean, Hetzner
- Docker + Docker Compose
- Self-managed everything

---

## 🚀 Step-by-Step Deployment (Using Azure as Example)

### Step 1: Create External Services

#### 1.1 PostgreSQL Database

**Azure Option:**
```bash
# Create resource group
az group create --name stress-detection --location eastus

# Create PostgreSQL server
az postgres flexible-server create \
  --resource-group stress-detection \
  --name stress-detection-db \
  --admin-user admin \
  --admin-password YourSecurePassword123! \
  --public-access enabled
```

**OR Use Supabase (simpler):**
1. Go to https://supabase.com
2. Create new project
3. Copy connection string:
   ```
   postgresql://user:password@db.xxxx.supabase.co:5432/postgres
   ```

#### 1.2 Redis Cache/Queue

**Azure Option:**
```bash
az redis create \
  --resource-group stress-detection \
  --name stress-redis \
  --location eastus \
  --sku Basic \
  --vm-size c0
```

**OR Redis Cloud (simpler):**
1. Go to https://redis.com/try-free/
2. Create free instance
3. Copy connection URL:
   ```
   redis://default:password@hostname:port
   ```

#### 1.3 HuggingFace API Key

1. Go to https://huggingface.co
2. Sign up/Login
3. Create API token:
   - Settings → Access Tokens
   - Create read token
   - Copy token (starts with `hf_`)

### Step 2: Deploy Backend Application

#### 2.1 Prepare Code for Deployment

```bash
# 1. Add production requirements
pip freeze > requirements-production.txt

# 2. Create .env.production file
cat > .env.production << EOF
DEBUG=False
SECRET_KEY=$(python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())")
ALLOWED_HOSTS=your-domain.com,www.your-domain.com
SUPABASE_DB_HOST=db.xxxxx.supabase.co
SUPABASE_DB_USER=postgres
SUPABASE_DB_PASSWORD=your_password
SUPABASE_DB_NAME=postgres
REDIS_URL=redis://default:password@hostname:port
HF_API_KEY=hf_your_api_key
HF_MODEL_ID=your-model-id
CELERY_BROKER_URL=redis://default:password@hostname:port
EOF

# 3. Commit to Git
git add .env.production
git commit -m "Add production configuration"
```

#### 2.2 Deploy to Azure App Service

```bash
# 1. Create App Service Plan
az appservice plan create \
  --name StressDetectionPlan \
  --resource-group stress-detection \
  --sku B1 \
  --is-linux

# 2. Create Web App
az webapp create \
  --resource-group stress-detection \
  --plan StressDetectionPlan \
  --name stress-detection-app \
  --runtime "PYTHON:3.10"

# 3. Configure environment variables
az webapp config appsettings set \
  --resource-group stress-detection \
  --name stress-detection-app \
  --settings \
    DEBUG=False \
    SUPABASE_DB_HOST=db.xxxxx.supabase.co \
    SUPABASE_DB_PASSWORD=your_password \
    REDIS_URL=redis://... \
    HF_API_KEY=hf_... \
    SECRET_KEY=$(python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())")

# 4. Deploy from Git
az webapp deployment source config-zip \
  --resource-group stress-detection \
  --name stress-detection-app \
  --src deployment.zip
```

#### 2.3 Deploy Using Docker (Recommended)

**Option 1: Azure Container Registry**

```bash
# 1. Create container registry
az acr create \
  --resource-group stress-detection \
  --name stressdetectionreg \
  --sku Basic

# 2. Build and push image
az acr build \
  --registry stressdetectionreg \
  --image stress-detection:latest .

# 3. Create container instance
az container create \
  --resource-group stress-detection \
  --name stress-detection-container \
  --image stressdetectionreg.azurecr.io/stress-detection:latest \
  --ports 8000 \
  --environment-variables \
    SUPABASE_DB_HOST=db.xxxxx.supabase.co \
    REDIS_URL=redis://...
```

**Option 2: Docker Compose on VPS**

```bash
# 1. SSH to your server
ssh root@your-vps-ip

# 2. Clone repository
git clone https://github.com/Ishan1923/ESP8266-WS-Testing
cd ESP8266-WS-Testing

# 3. Create production .env
nano .env

# 4. Start with Docker Compose
docker-compose up -d
```

### Step 3: Run Database Migrations

```bash
# Via App Service
az webapp remote-connection create \
  --resource-group stress-detection \
  --name stress-detection-app

python manage.py migrate --database=default

# OR via SSH to VPS
ssh user@your-vps
cd /app
python manage.py migrate
```

### Step 4: Set Up Celery Workers

**For Azure:**
```bash
# Create another App Service for workers
az webapp create \
  --resource-group stress-detection \
  --plan StressDetectionPlan \
  --name stress-detection-worker \
  --runtime "PYTHON:3.10"

# Deploy same code
# Configure to run: celery -A esp8266project worker -l info
```

**For VPS (Docker Compose):**
```bash
# Already included in docker-compose.yml
# 3 workers automatically start:
# - stress_celery_ingestion
# - stress_celery_inference
# - stress_celery_broadcast
```

### Step 5: Configure Domain & HTTPS

**Option 1: Azure**
```bash
# Add custom domain
az webapp config hostname add \
  --resource-group stress-detection \
  --webapp-name stress-detection-app \
  --hostname your-domain.com

# Enable HTTPS/SSL (automatic with Azure)
```

**Option 2: Use Cloudflare (works with any host)**
1. Go to https://cloudflare.com
2. Add your domain
3. Update nameservers
4. Enable SSL/TLS (Full)

---

## 📝 Configuration & Secrets Management

### Store Secrets Safely

**Azure Key Vault (Recommended):**
```bash
# Create Key Vault
az keyvault create \
  --resource-group stress-detection \
  --name StressDetectionVault

# Store secrets
az keyvault secret set \
  --vault-name StressDetectionVault \
  --name SUPABASE-DB-PASSWORD \
  --value your_password

az keyvault secret set \
  --vault-name StressDetectionVault \
  --name HF-API-KEY \
  --value hf_your_key
```

**OR Environment Variables:**
- Never commit `.env` to Git
- Use `.env.production` only locally
- Load from platform-specific secret manager

---

## 🔍 Post-Deployment Checklist

### Verify Services

```bash
# Check database connection
python manage.py dbshell

# Test Redis connection
redis-cli -u redis://... ping  # Should return PONG

# Check Celery workers
celery -A esp8266project inspect active

# Test HuggingFace API
curl -H "Authorization: Bearer hf_your_key" \
  https://huggingface.co/api/users/@me
```

### Monitor Logs

**Azure:**
```bash
# Stream logs
az webapp log tail \
  --resource-group stress-detection \
  --name stress-detection-app
```

**Docker:**
```bash
docker-compose logs -f web
docker-compose logs -f celery_worker_inference
```

### Test Endpoints

```bash
# Health check
curl https://your-domain.com/api/queue-status/

# Monitoring dashboard
# Open: https://your-domain.com/monitoring

# WebSocket test
wscat -c wss://your-domain.com/ws
```

---

## 💰 Cost Estimation (Azure)

| Service | Tier | Cost/Month |
|---------|------|-----------|
| App Service | B1 (1 core, 512MB) | $10-15 |
| PostgreSQL | B_Gen5_1 | $25 |
| Redis | Basic/0GB | $15-20 |
| Database backup | Automatic | Included |
| **Total** | | **~$50-55/month** |

**Cheaper Alternatives:**
- DigitalOcean VPS: $12/month (all-in-one)
- Redis Cloud free tier: $0-10/month
- Supabase free tier: $0-25/month

---

## 🔐 Security Hardening

### 1. Enable HTTPS/TLS
```bash
# Generate certificate (Let's Encrypt)
certbot certonly --standalone -d your-domain.com

# Configure Django
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
HSTS_SECONDS = 31536000
```

### 2. Database Security
```sql
-- Create restricted user (not admin)
CREATE USER app_user WITH PASSWORD 'strong_password';
GRANT CONNECT ON DATABASE stress_detection TO app_user;
GRANT USAGE ON SCHEMA public TO app_user;
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO app_user;
```

### 3. Rate Limiting
```python
# Add to settings.py
RATELIMIT_ENABLE = True
RATELIMIT_USE_CACHE = 'default'
```

### 4. Firewall Rules
```bash
# Azure Network Security Group
az network nsg rule create \
  --name AllowHTTPS \
  --nsg-name stress-nsg \
  --priority 100 \
  --source-address-prefixes '*' \
  --destination-port-ranges 443 \
  --access Allow
```

---

## 🚨 Troubleshooting

### Connection Issues

**Can't connect to database:**
```bash
# Check connection string
echo $SUPABASE_DB_HOST

# Test connectivity
psql "postgresql://user:password@host/dbname"

# Check firewall
az postgres flexible-server show --resource-group ... --name ...
```

**Redis not connecting:**
```bash
# Verify URL format
redis://default:password@hostname:port

# Test connection
redis-cli -u redis://... ping
```

### Celery Workers Not Running

```bash
# Check if broker is accessible
celery -A esp8266project inspect active

# View worker logs
docker-compose logs celery_worker_inference

# Restart workers
docker-compose restart celery_worker_ingestion
```

### High Latency

```bash
# Check API latency
curl -w "@curl-format.txt" https://your-domain.com/api/monitoring/

# Monitor queue depths
# Go to: https://your-domain.com/monitoring/

# Scale up workers
docker-compose up -d --scale celery_worker_inference=3
```

---

## 📊 Production Monitoring Setup

### 1. Application Insights (Azure)

```bash
# Create Application Insights
az monitor app-insights component create \
  --resource-group stress-detection \
  --app stress-detection-insights

# Add instrumentation to Django
pip install applicationinsights
```

### 2. Alerts

**Setup alerts for:**
- Queue depth > 1000
- API latency > 3000ms
- Worker crashes
- Redis disconnection
- Database errors

### 3. Backup Strategy

**Database:**
```bash
# Enable automated backups (daily)
az postgres flexible-server parameter set \
  --resource-group stress-detection \
  --name stress-detection-db \
  --subscription-relative-name retention_days \
  --value 7
```

**Redis:**
```bash
# Enable RDB snapshots (hourly)
# Or use Redis Cloud with automatic backups
```

---

## 🚀 Scaling Strategy

### Phase 1: Single Instance (MVP)
- 1 App Service (3 workers: ingestion, inference, broadcast)
- 1 Database instance
- 1 Redis instance
- **Cost**: ~$50/month

### Phase 2: Load Balancing (100+ users)
- 2-3 App Instances (auto-scaled)
- Database read replicas
- Redis Cluster
- **Cost**: ~$150-200/month

### Phase 3: Enterprise (1000+ users)
- Kubernetes cluster (AKS)
- Managed PostgreSQL (Multi-AZ)
- Redis Cluster (HA)
- CDN for static files
- **Cost**: ~$500-1000/month

---

## 📞 Service Providers Quick Links

| Service | Link | Free Tier |
|---------|------|-----------|
| Supabase | https://supabase.com | YES ($0) |
| Redis Cloud | https://redis.com/try-free/ | YES ($0) |
| HuggingFace | https://huggingface.co | YES |
| Azure | https://azure.com | $200 credit |
| AWS | https://aws.amazon.com | $200 credit |
| Vercel | https://vercel.com | YES |
| Cloudflare | https://cloudflare.com | YES |

---

## ✅ Final Deployment Checklist

- [ ] PostgreSQL database created & migrated
- [ ] Redis instance running
- [ ] HuggingFace API key obtained
- [ ] Backend deployed to server/container
- [ ] Environment variables configured
- [ ] Database migrations run
- [ ] Celery workers running (3 instances)
- [ ] Domain configured & HTTPS enabled
- [ ] Monitoring dashboard accessible
- [ ] WebSocket endpoint working
- [ ] Backup strategy in place
- [ ] Alerts configured
- [ ] Performance tested (latency <2s)
- [ ] Security hardened

---

**Ready to Deploy!** Choose your platform and follow the steps above. 🚀
