from django.contrib import admin

from apps.shops.models import Shop


@admin.register(Shop)
class ShopAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "city", "status", "created_at")
    list_filter = ("status", "city")
    search_fields = ("name", "owner__phone", "city")
    readonly_fields = ("created_at", "updated_at")
    actions = ("approve_shops", "block_shops")

    @admin.action(description="تأیید فروشگاه‌های انتخاب‌شده")
    def approve_shops(self, request, queryset):
        updated = queryset.update(status=Shop.Status.APPROVED)
        self.message_user(request, f"{updated} فروشگاه تأیید شد.")

    @admin.action(description="مسدود کردن فروشگاه‌های انتخاب‌شده")
    def block_shops(self, request, queryset):
        updated = queryset.update(status=Shop.Status.BLOCKED)
        self.message_user(request, f"{updated} فروشگاه مسدود شد.")
