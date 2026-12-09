from apps.panel.models import AuditLog


def client_ip(request):
    # REMOTE_ADDR only: X-Forwarded-For can be forged unless a trusted proxy sets it.
    return request.META.get("REMOTE_ADDR") or None


def log_action(request, action, target=None, summary=""):
    """Record a staff action. `target` is any model instance (optional)."""
    user = request.user
    AuditLog.objects.create(
        actor=user if user.is_authenticated else None,
        actor_label=getattr(user, "phone", "") or "",
        action=action,
        target_type=target._meta.model_name if target is not None else "",
        target_id=str(target.pk) if target is not None and target.pk is not None else "",
        summary=str(summary)[:255],
        ip_address=client_ip(request),
    )
