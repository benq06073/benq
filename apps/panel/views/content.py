from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.content.models import Banner, SiteText
from apps.content.texts import SITE_TEXTS, clear_cache, get_text
from apps.panel.audit import log_action
from apps.panel.forms import BannerForm, site_text_form_class
from apps.panel.permissions import staff_required


@staff_required
def banner_list(request):
    return render(request, "panel/banners_list.html", {"banners": Banner.objects.all()})


@staff_required
def banner_create(request):
    form = BannerForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        banner = form.save()
        log_action(request, "banner.create", banner, banner.title)
        messages.success(request, "بنر ساخته شد.")
        return redirect("panel:banners")
    return render(
        request,
        "panel/form_page.html",
        {"form": form, "title": "بنر جدید", "back": "panel:banners", "multipart": True},
    )


@staff_required
def banner_edit(request, pk):
    banner = get_object_or_404(Banner, pk=pk)
    form = BannerForm(request.POST or None, request.FILES or None, instance=banner)
    form.fields["image"].required = False
    if request.method == "POST" and form.is_valid():
        form.save()
        log_action(request, "banner.update", banner, banner.title)
        messages.success(request, "تغییرها ذخیره شد.")
        return redirect("panel:banners")
    return render(
        request,
        "panel/form_page.html",
        {"form": form, "title": f"ویرایش بنر «{banner.title}»", "back": "panel:banners", "multipart": True, "banner": banner},
    )


@staff_required
@require_POST
def banner_toggle(request, pk):
    banner = get_object_or_404(Banner, pk=pk)
    banner.is_active = not banner.is_active
    banner.save(update_fields=["is_active", "updated_at"])
    log_action(request, "banner.enable" if banner.is_active else "banner.disable", banner, banner.title)
    messages.success(request, "بنر فعال شد." if banner.is_active else "بنر غیرفعال شد.")
    return redirect("panel:banners")


@staff_required
@require_POST
def banner_delete(request, pk):
    banner = get_object_or_404(Banner, pk=pk)
    title = banner.title
    log_action(request, "banner.delete", banner, title)
    banner.delete()
    messages.success(request, f"بنر «{title}» حذف شد.")
    return redirect("panel:banners")


@staff_required
def site_texts(request):
    form_class = site_text_form_class()
    current = {key: get_text(key) for key in SITE_TEXTS}
    # Show only real overrides as values; blank fields mean "use the built-in text".
    overrides = dict(SiteText.objects.values_list("key", "value"))
    form = form_class(request.POST or None, initial=overrides)
    if request.method == "POST" and form.is_valid():
        changed = []
        for key in SITE_TEXTS:
            value = form.cleaned_data[key]
            if value:
                _obj, created = SiteText.objects.update_or_create(key=key, defaults={"value": value})
                if overrides.get(key) != value:
                    changed.append(key)
            elif key in overrides:
                SiteText.objects.filter(key=key).delete()
                changed.append(key)
        clear_cache()
        log_action(request, "texts.update", None, "، ".join(changed) or "بدون تغییر")
        messages.success(request, "متن‌ها ذخیره شد.")
        return redirect("panel:texts")
    return render(request, "panel/texts.html", {"form": form, "current": current})
