from django.apps import AppConfig


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.core"
    verbose_name = "صفحات اصلی"

    def ready(self):
        from django.contrib import admin

        admin.site.site_header = "مدیریت BENQ"
        admin.site.site_title = "BENQ"
        admin.site.index_title = "پنل مدیریت"
