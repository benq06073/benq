from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

handler404 = "apps.core.views.page_not_found"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("apps.core.urls")),
    path("accounts/", include("apps.accounts.urls")),
    path("phones/", include("apps.catalog.urls")),
    path("shops/", include("apps.shops.urls")),
    path("messages/", include("apps.messaging.urls")),
    path("orders/", include("apps.orders.urls")),
    path("panel/", include("apps.panel.urls")),
    path("api/", include("apps.catalog.api_urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
elif settings.SERVE_MEDIA:
    # Render free tier has no nginx media mount; serve public listing/brand images.
    urlpatterns += [
        re_path(
            r"^media/(?P<path>.*)$",
            serve,
            {"document_root": settings.MEDIA_ROOT},
        ),
    ]
