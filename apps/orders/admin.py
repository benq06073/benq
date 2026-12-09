from django.contrib import admin

from apps.orders.models import Coupon, Order, OrderItem, Payment, SellerReview


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("listing", "seller", "title", "price")
    can_delete = False


class PaymentInline(admin.TabularInline):
    model = Payment
    extra = 0
    readonly_fields = ("gateway", "authority", "ref_id", "amount", "status", "created_at")
    can_delete = False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("number", "buyer", "status", "total", "city", "paid_at", "created_at")
    list_filter = ("status", "city")
    search_fields = ("number", "buyer__phone", "recipient_name", "phone")
    readonly_fields = (
        "number",
        "buyer",
        "status",
        "total",
        "recipient_name",
        "phone",
        "city",
        "address",
        "paid_at",
        "created_at",
        "updated_at",
    )
    inlines = [OrderItemInline, PaymentInline]
    date_hierarchy = "created_at"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        # Status transitions must go through panel services (payment-aware).
        return request.user.is_superuser and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("authority", "order", "gateway", "amount", "status", "ref_id", "created_at")
    list_filter = ("status", "gateway")
    search_fields = ("authority", "ref_id", "order__number")
    readonly_fields = ("order", "gateway", "authority", "ref_id", "amount", "status", "created_at", "updated_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(SellerReview)
class SellerReviewAdmin(admin.ModelAdmin):
    # Staff can remove abusive reviews, but cannot change the buyer's rating or text.
    list_display = ("order", "seller", "buyer", "rating", "is_visible", "created_at")
    list_filter = ("rating", "is_visible")
    search_fields = ("order__number", "seller__phone", "buyer__phone", "comment")
    readonly_fields = ("order", "seller", "buyer", "rating", "comment", "created_at")

    def has_add_permission(self, request):
        return False


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = ("code", "kind", "value", "is_active", "starts_at", "ends_at", "usage_limit")
    list_filter = ("kind", "is_active")
    search_fields = ("code", "title")
