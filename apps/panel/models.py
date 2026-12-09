from django.conf import settings
from django.db import models


class PanelCapability(models.Model):
    """
    Unmanaged holder for custom panel permissions.
    Assign via Django admin / auth Groups — never auto-grant on staff flag alone.
    """

    class Meta:
        managed = False
        default_permissions = ()
        permissions = (
            ("refund_orders", "می‌تواند سفارش را بازپرداخت کند"),
            ("export_reports", "می‌تواند گزارش فروش را خروجی بگیرد"),
            ("reverify_payments", "می‌تواند پرداخت را از درگاه استعلام کند"),
            ("manage_users", "می‌تواند حساب کاربران غیرمدیر را مدیریت کند"),
        )


class AuditLog(models.Model):
    """Append-only record of what staff did in the management panel."""

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_entries",
        verbose_name="مدیر",
    )
    # Snapshot, so the log stays readable even if the account is later removed.
    actor_label = models.CharField("شماره مدیر", max_length=32)
    action = models.CharField("عملیات", max_length=48)
    target_type = models.CharField("نوع هدف", max_length=32, blank=True)
    target_id = models.CharField("شناسه هدف", max_length=40, blank=True)
    summary = models.CharField("توضیح", max_length=255, blank=True)
    ip_address = models.GenericIPAddressField("نشانی IP", null=True, blank=True)
    created_at = models.DateTimeField("زمان", auto_now_add=True)

    class Meta:
        verbose_name = "گزارش عملیات"
        verbose_name_plural = "گزارش عملیات مدیریت"
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["action", "-created_at"])]

    def __str__(self):
        return f"{self.actor_label}: {self.action}"
