"""Fine-grained panel capabilities (Django auth permissions)."""

# Codenames live on unmanaged model apps.panel.PanelCapability
REFUND_ORDERS = "panel.refund_orders"
EXPORT_REPORTS = "panel.export_reports"
REVERIFY_PAYMENTS = "panel.reverify_payments"
MANAGE_USERS = "panel.manage_users"

ALL_CAPABILITIES = (
    REFUND_ORDERS,
    EXPORT_REPORTS,
    REVERIFY_PAYMENTS,
    MANAGE_USERS,
)


def user_has_capability(user, permission: str) -> bool:
    if not user.is_authenticated or not user.is_active or not user.is_staff:
        return False
    if user.is_superuser:
        return True
    return user.has_perm(permission)
