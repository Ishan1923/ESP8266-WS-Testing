import os
from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'esp8266project.settings')

from django.conf import settings
from .celery import app as celery_app

__all__ = ('celery_app',)

# Ensure tasks are loaded
celery_app.autodiscover_tasks()