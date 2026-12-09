from django.contrib import admin

from apps.messaging.models import Conversation, Message


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("id", "listing", "buyer", "seller", "updated_at")
    search_fields = ("buyer__phone", "seller__phone", "listing__model_name")
    readonly_fields = ("created_at", "updated_at")


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("id", "conversation", "sender", "created_at", "read_at")
    list_filter = ("read_at",)
    search_fields = ("body", "sender__phone")
    readonly_fields = ("created_at",)
