from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.catalog.models import Listing


class ConversationQuerySet(models.QuerySet):
    def for_user(self, user):
        return self.filter(Q(buyer=user) | Q(seller=user))


class Conversation(models.Model):
    listing = models.ForeignKey(
        Listing,
        on_delete=models.CASCADE,
        related_name="conversations",
        verbose_name="آگهی",
    )
    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="buyer_conversations",
        verbose_name="خریدار",
    )
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="seller_conversations",
        verbose_name="فروشنده",
    )
    created_at = models.DateTimeField("ساخته شده", auto_now_add=True)
    updated_at = models.DateTimeField("آخرین فعالیت", auto_now=True)

    objects = ConversationQuerySet.as_manager()

    class Meta:
        verbose_name = "گفت‌وگو"
        verbose_name_plural = "گفت‌وگوها"
        ordering = ["-updated_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["listing", "buyer"],
                name="unique_listing_buyer_conversation",
            ),
        ]

    def __str__(self):
        return f"گفت‌وگو {self.pk} · {self.listing}"

    def includes_user_id(self, user_id):
        return user_id in {self.buyer_id, self.seller_id}

    def includes(self, user):
        return self.includes_user_id(user.pk)

    def other_party(self, user):
        return self.seller if user.pk == self.buyer_id else self.buyer


class Message(models.Model):
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="messages",
        verbose_name="گفت‌وگو",
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_messages",
        verbose_name="فرستنده",
    )
    body = models.TextField("متن پیام", max_length=2000)
    created_at = models.DateTimeField("زمان ارسال", auto_now_add=True)
    read_at = models.DateTimeField("زمان خواندن", null=True, blank=True)

    class Meta:
        verbose_name = "پیام"
        verbose_name_plural = "پیام‌ها"
        ordering = ["created_at", "id"]
        indexes = [models.Index(fields=["conversation", "read_at"])]

    def __str__(self):
        return f"پیام {self.pk}"
