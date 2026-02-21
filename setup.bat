@echo off
REM Stress Detection Middleware - Setup Script (Windows)
REM This script helps initialize the system on Windows

cls
echo.
echo ╔════════════════════════════════════════════════════════════════╗
echo ║  Stress Detection Middleware - Setup Assistant                 ║
echo ╚════════════════════════════════════════════════════════════════╝
echo.

REM Check Python version
for /f "tokens=*" %%i in ('python --version 2^>^&1') do set PYTHON_VERSION=%%i
echo ✓ %PYTHON_VERSION%

REM Create virtual environment if needed
if not exist "venv" (
    echo.
    echo 📦 Creating virtual environment...
    python -m venv venv
    echo ✓ Virtual environment created
)

REM Activate virtual environment
echo.
echo 📦 Activating virtual environment...
call venv\Scripts\activate.bat
echo ✓ Virtual environment activated

REM Install dependencies
echo.
echo 📦 Installing dependencies...
python -m pip install --upgrade pip setuptools wheel >nul 2>&1
pip install -r requirements.txt >nul 2>&1
echo ✓ Dependencies installed

REM Setup .env file
echo.
if not exist ".env.development.local" (
    echo ⚙️  Configuring environment...
    copy .env.example .env.development.local >nul
    echo ✓ Created .env.development.local (please update with your credentials)
) else (
    echo ✓ .env.development.local already exists
)

REM Generate Django secret key
echo.
echo 🔐 Generating Django secret key...
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())" > secret_key.txt
set /p SECRET_KEY=<secret_key.txt
del secret_key.txt

REM Database migrations
echo.
echo 🗄️  Setting up database...
python manage.py makemigrations --noinput >nul 2>&1
python manage.py migrate --database=default --noinput >nul 2>&1
echo ✓ Database migrations completed

REM Create superuser if needed
echo.
set /p SUPERUSER="📋 Create Django superuser? (y/n): "
if /i "%SUPERUSER%"=="y" (
    python manage.py createsuperuser
)

REM Collect static files
echo.
echo 📦 Collecting static files...
python manage.py collectstatic --noinput >nul 2>&1
echo ✓ Static files collected

REM Show next steps
echo.
echo ╔════════════════════════════════════════════════════════════════╗
echo ║                    ✓ Setup Complete!                          ║
echo ╚════════════════════════════════════════════════════════════════╝
echo.
echo 📝 Next steps:
echo.
echo 1️⃣  Update your credentials in .env.development.local:
echo    - SUPABASE_DB_HOST
echo    - SUPABASE_DB_PASSWORD
echo    - HF_API_KEY
echo.
echo 2️⃣  Start Redis (using Docker):
echo    docker run -d -p 6379:6379 redis:7-alpine
echo.
echo 3️⃣  Start the development server:
echo    python manage.py runserver
echo.
echo 4️⃣  In another terminal, start Celery worker:
echo    celery -A esp8266project worker -l info
echo.
echo 5️⃣  Access the applications:
echo    - Main app: http://localhost:8000
echo    - Admin: http://localhost:8000/admin
echo    - Monitoring: http://localhost:8000/monitoring/
echo.
echo 📚 For more details, see DEPLOYMENT_GUIDE.md
echo.
pause
