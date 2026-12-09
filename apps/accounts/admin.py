from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.contrib.auth.forms import UserChangeForm, UserCreationForm

from apps.accounts.models import User


class AdminUserCreationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("phone", "first_name", "last_name", "role", "city")


class AdminUserChangeForm(UserChangeForm):
    class Meta:
        model = User
        fields = "__all__"


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    form = AdminUserChangeForm
    add_form = AdminUserCreationForm
    ordering = ("-date_joined",)
    list_display = ("phone", "first_name", "last_name", "role", "city", "is_active", "is_staff")
    list_filter = ("role", "is_active", "is_staff", "city")
    search_fields = ("phone", "first_name", "last_name")
    readonly_fields = ("last_login", "date_joined")
    filter_horizontal = ("groups", "user_permissions")

    def get_fieldsets(self, request, obj=None):
        base = (
            (None, {"fields": ("phone", "password")}),
            ("مشخصات", {"fields": ("first_name", "last_name", "role", "city")}),
            ("وضعیت", {"fields": ("is_active",)}),
            ("تاریخ‌ها", {"fields": ("last_login", "date_joined")}),
        )
        if request.user.is_superuser:
            return (
                (None, {"fields": ("phone", "password")}),
                ("مشخصات", {"fields": ("first_name", "last_name", "role", "city")}),
                (
                    "دسترسی",
                    {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")},
                ),
                ("تاریخ‌ها", {"fields": ("last_login", "date_joined")}),
            )
        return base

    def get_add_fieldsets(self, request):
        return (
            (
                None,
                {
                    "classes": ("wide",),
                    "fields": ("phone", "first_name", "last_name", "role", "city", "password1", "password2"),
                },
            ),
        )

    def has_change_permission(self, request, obj=None):
        if obj is not None and (obj.is_staff or obj.is_superuser) and not request.user.is_superuser:
            return False
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser
