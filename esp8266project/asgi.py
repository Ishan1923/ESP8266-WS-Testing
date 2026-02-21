import os
import django
from django.core.asgi import get_asgi_application
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.auth import AuthMiddlewareStack

# 1. Set the settings module
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'esp8266project.settings')

# 2. Initialize Django setup FIRST
django.setup()

# 3. Import routing ONLY after django.setup()
from esp8266project.routing import websocket_urlpatterns

# 4. Define the application
application = ProtocolTypeRouter({
    "http": get_asgi_application(),
    "websocket": AuthMiddlewareStack(
        URLRouter(
            websocket_urlpatterns
        )
    ),
})