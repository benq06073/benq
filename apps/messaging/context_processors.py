from apps.messaging.models import Conversation, Message


def unread_messages(request):
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {"unread_messages_count": 0}
    count = (
        Message.objects.filter(
            conversation__in=Conversation.objects.for_user(user),
            read_at__isnull=True,
        )
        .exclude(sender=user)
        .count()
    )
    return {"unread_messages_count": count}
