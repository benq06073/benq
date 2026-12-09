from django.http import HttpResponse
from django.shortcuts import render

from apps.panel import reports
from apps.panel.audit import log_action
from apps.panel.forms import ReportForm
from apps.panel.permissions import capability_required, staff_required
from apps.panel.rbac import EXPORT_REPORTS, user_has_capability


def _report_from_request(request):
    """Validate the GET parameters; fall back to this Jalali year's monthly report when absent/invalid."""
    today = reports.jalali_today()
    initial = {"kind": "monthly", "year": today.year, "month": today.month}
    form = ReportForm(request.GET) if request.GET else ReportForm(initial=initial)
    if request.GET and form.is_valid():
        data = form.cleaned_data
    else:
        data = initial
        if request.GET:
            form = ReportForm(initial=initial)
    kind = data["kind"]
    report = reports.build_report(kind, data["year"], data.get("month") or today.month)
    return form, report, data


@staff_required
def report_view(request):
    form, report, data = _report_from_request(request)
    return render(
        request,
        "panel/reports.html",
        {
            "form": form,
            "report": report,
            "kinds": reports.KINDS,
            "query": request.GET.urlencode(),
            "can_export_reports": user_has_capability(request.user, EXPORT_REPORTS),
        },
    )


@capability_required(EXPORT_REPORTS)
def report_export(request):
    _form, report, data = _report_from_request(request)
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="benq-sales-{data["kind"]}-{data["year"]}.csv"'
    response.write("\ufeff")  # BOM so Excel reads the Persian text correctly
    reports.write_csv(report, response)
    log_action(request, "report.export", None, report.title)
    return response


@capability_required(EXPORT_REPORTS)
def report_export_excel(request):
    _form, report, data = _report_from_request(request)
    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response["Content-Disposition"] = f'attachment; filename="benq-sales-{data["kind"]}-{data["year"]}.xlsx"'
    reports.write_xlsx(report, response)
    log_action(request, "report.export", None, f"{report.title} (Excel)")
    return response
