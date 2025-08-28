"""
ASGI config for hyper_rft project with Django Channels.

Exposes the ASGI callable named ``application`` supporting both HTTP and WebSocket.
"""

import os

from django.core.asgi import get_asgi_application
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.auth import AuthMiddlewareStack

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'hyper_rft.settings')

django_asgi_app = get_asgi_application()

import hyper_rft.routing  # noqa: E402

application = ProtocolTypeRouter({
    'http': django_asgi_app,
    'websocket': AuthMiddlewareStack(
        URLRouter(hyper_rft.routing.websocket_urlpatterns)
    ),
})
