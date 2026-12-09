from django.core.paginator import Paginator
from django.shortcuts import redirect
from django.utils.http import url_has_allowed_host_and_scheme


def filter_form(form_class, request):
    """Bind a GET filter form. Returns (form, cleaned_filters); invalid input yields no filters."""
    form = form_class(request.GET) if request.GET else form_class()
    cleaned = form.cleaned_data if request.GET and form.is_valid() else {}
    return form, cleaned


def paginate(request, queryset, per_page=25):
    return Paginator(queryset, per_page).get_page(request.GET.get("page"))


def redirect_back(request, fallback, *args, **kwargs):
    """Redirect to the page the action came from, but only if it is on this site."""
    target = request.POST.get("next", "")
    if target and url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return redirect(target)
    return redirect(fallback, *args, **kwargs)
