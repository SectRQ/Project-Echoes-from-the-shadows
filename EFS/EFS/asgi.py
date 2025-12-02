"""
ASGI config for EFS project.

It exposes the ASGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/5.2/howto/deployment/asgi/
"""

import os
from django.core.asgi import get_asgi_application
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.auth import AuthMiddlewareStack
import dashboard.routing

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'EFS.settings')

application = ProtocolTypeRouter({
    "http": get_asgi_application(),
    "websocket": AuthMiddlewareStack(
        URLRouter(
            dashboard.routing.websocket_urlpatterns
        )
    ),
})

import asyncio
from mdns import start_mdns

async def startup():
    try:
        start_mdns()
        print("[mDNS] gestart vanuit ASGI")
    except Exception as e:
        print("[mDNS] kon niet starten:", e)

# Roep het async startup aan
asyncio.get_event_loop().create_task(startup())