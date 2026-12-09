from django.urls import path

from apps.panel import views

app_name = "panel"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    # Products and images
    path("products/", views.product_list, name="products"),
    path("products/new/", views.product_create, name="product_create"),
    path("products/<int:pk>/", views.product_edit, name="product_edit"),
    path("products/<int:pk>/action/", views.product_action, name="product_action"),
    path("products/<int:pk>/delete/", views.product_delete, name="product_delete"),
    path("products/<int:pk>/images/", views.product_images, name="product_images"),
    # Inventory and prices
    path("inventory/", views.inventory_list, name="inventory"),
    path("inventory/bulk/", views.inventory_bulk, name="inventory_bulk"),
    path("inventory/<int:pk>/update/", views.inventory_update, name="inventory_update"),
    # Orders and shipping
    path("orders/", views.order_list, name="orders"),
    path("orders/<str:number>/", views.order_detail, name="order_detail"),
    path("orders/<str:number>/action/", views.order_action, name="order_action"),
    # Users and shops
    path("users/", views.user_list, name="users"),
    path("users/<int:pk>/", views.user_detail, name="user_detail"),
    path("users/<int:pk>/action/", views.user_action, name="user_action"),
    path("shops/", views.shop_list, name="shops"),
    path("shops/<int:pk>/status/", views.shop_status, name="shop_status"),
    # Payments
    path("payments/", views.payment_list, name="payments"),
    path("payments/<int:pk>/", views.payment_detail, name="payment_detail"),
    path("payments/<int:pk>/verify/", views.payment_verify, name="payment_verify"),
    # Coupons
    path("coupons/", views.coupon_list, name="coupons"),
    path("coupons/new/", views.coupon_create, name="coupon_create"),
    path("coupons/<int:pk>/", views.coupon_edit, name="coupon_edit"),
    path("coupons/<int:pk>/toggle/", views.coupon_toggle, name="coupon_toggle"),
    path("coupons/<int:pk>/delete/", views.coupon_delete, name="coupon_delete"),
    # Reviews
    path("reviews/", views.review_list, name="reviews"),
    path("reviews/<int:pk>/action/", views.review_action, name="review_action"),
    # Banners and site texts
    path("banners/", views.banner_list, name="banners"),
    path("banners/new/", views.banner_create, name="banner_create"),
    path("banners/<int:pk>/", views.banner_edit, name="banner_edit"),
    path("banners/<int:pk>/toggle/", views.banner_toggle, name="banner_toggle"),
    path("banners/<int:pk>/delete/", views.banner_delete, name="banner_delete"),
    path("texts/", views.site_texts, name="texts"),
    # Reports and audit
    path("reports/", views.report_view, name="reports"),
    path("reports/export/", views.report_export, name="report_export"),
    path("reports/export/excel/", views.report_export_excel, name="report_export_excel"),
    path("audit/", views.audit_list, name="audit"),
]
