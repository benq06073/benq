from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.views.decorators.cache import never_cache

from apps.panel.rbac import user_has_capability


def _guard(view, *, superuser_only=False, permission=None):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        user = request.user
        if not user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not (user.is_active and user.is_staff):
            # Regular users get a plain 404 so the panel's existence is not advertised.
            raise Http404()
        if superuser_only and not user.is_superuser:
            raise PermissionDenied()
        if permission and not user_has_capability(user, permission):
            raise PermissionDenied()
        response = view(request, *args, **kwargs)
        response["X-Robots-Tag"] = "noindex, nofollow"
        return response

    # never_cache adds Cache-Control: no-store style headers: panel pages hold personal data.
    return never_cache(wrapper)


def staff_required(view):
    return _guard(view, superuser_only=False)


def superuser_required(view):
    return _guard(view, superuser_only=True)


def capability_required(permission: str):
    """Staff + explicit Django permission (superusers always pass)."""

    def decorator(view):
        return _guard(view, permission=permission)

    return decorator
