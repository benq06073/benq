from django.contrib import admin

from apps.content.models import Banner, SiteText


@admin.register(Banner)
class BannerAdmin(admin.ModelAdmin):
    list_display = ("title", "placement", "sort_order", "is_active", "starts_at", "ends_at")
    list_filter = ("placement", "is_active")
    search_fields = ("title",)


@admin.register(SiteText)
class SiteTextAdmin(admin.ModelAdmin):
    list_display = ("key", "updated_at")
    search_fields = ("key", "value")
