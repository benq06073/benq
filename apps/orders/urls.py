from django.urls import path

from apps.orders import views

app_name = "orders"

# Specific routes must come before the catch-all order-number route.
urlpatterns = [
    path("cart/", views.cart_view, name="cart"),
    path("cart/add/<slug:slug>/", views.cart_add, name="cart_add"),
    path("cart/remove/<int:item_id>/", views.cart_remove, name="cart_remove"),
    path("cart/coupon/", views.cart_coupon_apply, name="cart_coupon_apply"),
    path("cart/coupon/remove/", views.cart_coupon_remove, name="cart_coupon_remove"),
    path("checkout/", views.checkout_view, name="checkout"),
    path("sales/", views.sales, name="sales"),
    path("payment/callback/", views.payment_callback, name="payment_callback"),
    path("payment/sandbox/<str:authority>/", views.sandbox_pay, name="sandbox_pay"),
    path("", views.order_list, name="list"),
    path("<str:number>/pay/", views.order_pay, name="pay"),
    path("<str:number>/review/<int:seller_id>/", views.review_create, name="review"),
    path("<str:number>/", views.order_detail, name="detail"),
]
