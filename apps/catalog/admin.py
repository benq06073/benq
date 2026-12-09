from django.contrib import admin
from django.utils import timezone
from django.utils.html import format_html

from apps.catalog.models import Brand, Listing, ListingImage, ListingPriceHistory


class ListingImageInline(admin.StackedInline):
    model = ListingImage
    extra = 1
    fields = ("preview", "image", "sort_order")
    readonly_fields = ("preview",)
    ordering = ("sort_order", "id")

    @admin.display(description="پیش‌نمایش")
    def preview(self, obj):
        if not obj.pk or not obj.image:
            return "هنوز تصویری ذخیره نشده"
        return format_html(
            '<img src="{}" alt="" style="max-width:220px;max-height:160px;border-radius:12px;'
            'border:1px solid #ddd;background:#f7f7f7;object-fit:contain;" />',
            obj.image.url,
        )


class ListingPriceHistoryInline(admin.TabularInline):
    model = ListingPriceHistory
    extra = 0
    can_delete = False
    fields = ("price", "recorded_at")
    readonly_fields = ("price", "recorded_at")
    ordering = ("-recorded_at", "-id")

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display = ("logo_thumb", "name", "slug", "group", "is_active", "sort_order")
    list_display_links = ("logo_thumb", "name")
    list_filter = ("group", "is_active")
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name",)
    readonly_fields = ("logo_preview",)
    fields = ("name", "slug", "group", "logo_preview", "logo", "is_active", "sort_order")

    @admin.display(description="لوگو")
    def logo_thumb(self, obj):
        if not obj.logo:
            return "—"
        return format_html(
            '<img src="{}" alt="" style="width:48px;height:48px;object-fit:contain;'
            'border-radius:8px;background:#f7f7f7;border:1px solid #ddd;" />',
            obj.logo.url,
        )

    @admin.display(description="پیش‌نمایش لوگو")
    def logo_preview(self, obj):
        if not obj.pk or not obj.logo:
            return "هنوز لوگویی ذخیره نشده"
        return format_html(
            '<img src="{}" alt="" style="max-width:180px;max-height:120px;object-fit:contain;'
            'border-radius:12px;background:#f7f7f7;border:1px solid #ddd;padding:8px;" />',
            obj.logo.url,
        )


@admin.register(Listing)
class ListingAdmin(admin.ModelAdmin):
    list_display = (
        "model_name",
        "brand",
        "category",
        "seller",
        "city",
        "price",
        "status",
        "is_featured",
        "published_at",
    )
    list_filter = ("category", "status", "is_featured", "brand", "city", "seller_kind", "condition")
    search_fields = ("model_name", "model_name_en", "seller__phone", "city", "description")
    autocomplete_fields = ("seller", "brand", "shop")
    inlines = [ListingImageInline, ListingPriceHistoryInline]
    actions = ("approve_listings", "reject_listings", "mark_featured", "clear_featured")

    @admin.action(description="تأیید و انتشار آگهی‌های انتخاب‌شده")
    def approve_listings(self, request, queryset):
        now = timezone.now()
        for listing in queryset:
            listing.status = Listing.Status.PUBLISHED
            if listing.published_at is None:
                listing.published_at = now
            listing.save(update_fields=["status", "published_at"])
        self.message_user(request, "آگهی‌های انتخاب‌شده منتشر شدند.")

    @admin.action(description="رد کردن آگهی‌های انتخاب‌شده")
    def reject_listings(self, request, queryset):
        queryset.update(status=Listing.Status.REJECTED, is_featured=False)
        self.message_user(request, "آگهی‌های انتخاب‌شده رد شدند.")

    @admin.action(description="نشان کردن به‌عنوان آگهی ویژه")
    def mark_featured(self, request, queryset):
        queryset.filter(status=Listing.Status.PUBLISHED).update(is_featured=True)
        self.message_user(request, "آگهی‌های منتشرشده انتخابی ویژه شدند.")

    @admin.action(description="برداشتن نشان ویژه")
    def clear_featured(self, request, queryset):
        queryset.update(is_featured=False)
        self.message_user(request, "نشان ویژه برداشته شد.")


@admin.register(ListingImage)
class ListingImageAdmin(admin.ModelAdmin):
    list_display = ("thumb", "listing", "sort_order", "created_at")
    list_editable = ("sort_order",)
    list_filter = ("listing__brand",)
    search_fields = ("listing__model_name", "listing__slug", "listing__id")
    autocomplete_fields = ("listing",)
    readonly_fields = ("preview", "created_at")
    fields = ("listing", "preview", "image", "sort_order", "created_at")
    ordering = ("listing_id", "sort_order", "id")

    @admin.display(description="تصویر")
    def thumb(self, obj):
        if not obj.image:
            return "—"
        return format_html(
            '<img src="{}" alt="" style="width:64px;height:64px;object-fit:contain;'
            'border-radius:8px;background:#f7f7f7;border:1px solid #ddd;" />',
            obj.image.url,
        )

    @admin.display(description="پیش‌نمایش")
    def preview(self, obj):
        if not obj.pk or not obj.image:
            return "هنوز تصویری ذخیره نشده"
        return format_html(
            '<img src="{}" alt="" style="max-width:320px;max-height:240px;border-radius:12px;'
            'border:1px solid #ddd;background:#f7f7f7;object-fit:contain;" />',
            obj.image.url,
        )
