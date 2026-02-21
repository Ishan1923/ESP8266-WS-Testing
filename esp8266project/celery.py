import os
from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'esp8266project.settings')

app = Celery('esp8266project')
app.conf.imports = ('esp8266project.celery_tasks',)
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()

@app.task(bind=True)
def debug_task(self):
    print(f'Request: {self.request!r}')
