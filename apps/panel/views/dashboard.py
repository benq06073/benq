from django.shortcuts import render

from apps.panel import stats
from apps.panel.permissions import staff_required


@staff_required
def dashboard(request):
    return render(request, "panel/dashboard.html", stats.dashboard_context())
