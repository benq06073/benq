from django.db.models import Q
from django.shortcuts import render

from apps.panel.forms import AuditFilterForm
from apps.panel.models import AuditLog
from apps.panel.permissions import staff_required
from apps.panel.views.common import filter_form, paginate


@staff_required
def audit_list(request):
    form, cleaned = filter_form(AuditFilterForm, request)
    queryset = AuditLog.objects.select_related("actor")
    query = cleaned.get("q", "")
    if query:
        queryset = queryset.filter(
            Q(actor_label__icontains=query) | Q(action__icontains=query) | Q(summary__icontains=query)
        )
    page = paginate(request, queryset, per_page=40)
    return render(request, "panel/audit.html", {"form": form, "page": page})
