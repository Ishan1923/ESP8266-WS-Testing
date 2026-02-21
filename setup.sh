#!/bin/bash

# Stress Detection Middleware - Setup Script
# This script helps initialize the system

set -e

echo "╔════════════════════════════════════════════════════════════════╗"
echo "║  Stress Detection Middleware - Setup Assistant                 ║"
echo "╚════════════════════════════════════════════════════════════════╝"
echo ""

# Check Python version
python_version=$(python3 --version 2>&1 | awk '{print $2}')
echo "✓ Python version: $python_version"

# Create virtual environment if needed
if [ ! -d "venv" ]; then
    echo ""
    echo "📦 Creating virtual environment..."
    python3 -m venv venv
    echo "✓ Virtual environment created"
fi

# Activate virtual environment
echo ""
echo "📦 Activating virtual environment..."
source venv/bin/activate
echo "✓ Virtual environment activated"

# Install dependencies
echo ""
echo "📦 Installing dependencies..."
pip install --upgrade pip setuptools wheel > /dev/null 2>&1
pip install -r requirements.txt > /dev/null 2>&1
echo "✓ Dependencies installed"

# Setup .env file
echo ""
if [ ! -f ".env.development.local" ]; then
    echo "⚙️  Configuring environment..."
    cp .env.example .env.development.local
    echo "✓ Created .env.development.local (please update with your credentials)"
else
    echo "✓ .env.development.local already exists"
fi

# Generate Django secret key
echo ""
echo "🔐 Generating Django secret key..."
SECRET_KEY=$(python3 -c 'from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())')

# Update .env with generated secret key
if grep -q "SECRET_KEY=your-django-secret-key" .env.development.local; then
    if [[ "$OSTYPE" == "darwin"* ]]; then
        sed -i '' "s/SECRET_KEY=your-django-secret-key.*/SECRET_KEY=$SECRET_KEY/" .env.development.local
    else
        sed -i "s/SECRET_KEY=your-django-secret-key.*/SECRET_KEY=$SECRET_KEY/" .env.development.local
    fi
    echo "✓ Secret key generated and set"
fi

# Database migrations
echo ""
echo "🗄️  Setting up database..."
python manage.py makemigrations --noinput > /dev/null 2>&1 || true
python manage.py migrate --database=default --noinput > /dev/null 2>&1
echo "✓ Database migrations completed"

# Create superuser if needed
echo ""
read -p "📋 Create Django superuser? (y/n): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    python manage.py createsuperuser
fi

# Collect static files
echo ""
echo "📦 Collecting static files..."
python manage.py collectstatic --noinput > /dev/null 2>&1
echo "✓ Static files collected"

# Show next steps
echo ""
echo "╔════════════════════════════════════════════════════════════════╗"
echo "║                    ✓ Setup Complete!                          ║"
echo "╚════════════════════════════════════════════════════════════════╝"
echo ""
echo "📝 Next steps:"
echo ""
echo "1️⃣  Update your credentials in .env.development.local:"
echo "   - SUPABASE_DB_HOST"
echo "   - SUPABASE_DB_PASSWORD"
echo "   - HF_API_KEY"
echo ""
echo "2️⃣  Start Redis:"
echo "   docker run -d -p 6379:6379 redis:7-alpine"
echo ""
echo "3️⃣  Start the development server:"
echo "   python manage.py runserver"
echo ""
echo "4️⃣  In another terminal, start Celery worker:"
echo "   celery -A esp8266project worker -l info"
echo ""
echo "5️⃣  Access the applications:"
echo "   - Main app: http://localhost:8000"
echo "   - Admin: http://localhost:8000/admin"
echo "   - Monitoring: http://localhost:8000/monitoring/"
echo ""
echo "📚 For more details, see DEPLOYMENT_GUIDE.md"
echo ""
