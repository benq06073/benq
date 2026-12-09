from django.urls import path

from apps.messaging.consumers import ConversationConsumer

websocket_urlpatterns = [
    path("ws/messages/<int:pk>/", ConversationConsumer.as_asgi()),
]
