import time

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django import forms
from django.core.cache import cache
from django.utils import timezone

from apps.core.templatetags.benq import fa_datetime
from apps.messaging.forms import clean_message_body
from apps.messaging.models import Conversation, Message

CLOSE_UNAUTHENTICATED = 4401
CLOSE_FORBIDDEN = 4403
MESSAGE_RATE_LIMIT = 20
MESSAGE_RATE_WINDOW = 60


class ConversationConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        user = self.scope.get("user")
        if user is None or not user.is_authenticated or not user.is_active:
            await self.close(code=CLOSE_UNAUTHENTICATED)
            return

        self.conversation_id = int(self.scope["url_route"]["kwargs"]["pk"])
        self.group_name = f"conversation_{self.conversation_id}"

        allowed = await self._mark_read_if_participant(user.pk)
        if not allowed:
            await self.close(code=CLOSE_FORBIDDEN)
            return

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        group_name = getattr(self, "group_name", None)
        if group_name:
            await self.channel_layer.group_discard(group_name, self.channel_name)

    async def receive_json(self, content, **kwargs):
        user = self.scope.get("user")
        if user is None or not user.is_authenticated or not user.is_active:
            await self.close(code=CLOSE_UNAUTHENTICATED)
            return

        if not await self._is_participant(user.pk):
            await self.close(code=CLOSE_FORBIDDEN)
            return

        if not self._allow_message(user.pk):
            await self.send_json({"type": "error", "message": "پیام‌ها خیلی سریع ارسال می‌شوند. کمی صبر کنید."})
            return

        raw_body = content.get("body") if isinstance(content, dict) else None
        try:
            body = clean_message_body(raw_body)
        except forms.ValidationError as exc:
            await self.send_json({"type": "error", "message": exc.messages[0]})
            return

        payload = await self._create_message(user.pk, body)
        if payload is None:
            await self.close(code=CLOSE_FORBIDDEN)
            return
        await self.channel_layer.group_send(
            self.group_name,
            {"type": "chat.message", "message": payload},
        )

    async def chat_message(self, event):
        await self.send_json({"type": "message", **event["message"]})

    def _allow_message(self, user_id):
        key = f"ws:msg:{user_id}:{self.conversation_id}"
        now = time.time()
        bucket = cache.get(key) or []
        bucket = [ts for ts in bucket if now - ts < MESSAGE_RATE_WINDOW]
        if len(bucket) >= MESSAGE_RATE_LIMIT:
            cache.set(key, bucket, timeout=MESSAGE_RATE_WINDOW)
            return False
        bucket.append(now)
        cache.set(key, bucket, timeout=MESSAGE_RATE_WINDOW)
        return True

    @database_sync_to_async
    def _is_participant(self, user_id):
        conversation = Conversation.objects.filter(pk=self.conversation_id).first()
        return bool(conversation and conversation.includes_user_id(user_id))

    @database_sync_to_async
    def _mark_read_if_participant(self, user_id):
        conversation = Conversation.objects.filter(pk=self.conversation_id).first()
        if conversation is None or not conversation.includes_user_id(user_id):
            return False
        Message.objects.filter(conversation_id=self.conversation_id, read_at__isnull=True).exclude(
            sender_id=user_id
        ).update(read_at=timezone.now())
        return True

    @database_sync_to_async
    def _create_message(self, user_id, body):
        conversation = Conversation.objects.filter(pk=self.conversation_id).first()
        if conversation is None or not conversation.includes_user_id(user_id):
            return None
        message = Message.objects.create(
            conversation_id=self.conversation_id,
            sender_id=user_id,
            body=body,
        )
        Conversation.objects.filter(pk=self.conversation_id).update(updated_at=timezone.now())
        return {
            "id": message.pk,
            "body": message.body,
            "sender_id": message.sender_id,
            "sender": message.sender.display_name,
            "created_at": fa_datetime(message.created_at),
        }
