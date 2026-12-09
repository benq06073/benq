from django.urls import path

from apps.shops import views

app_name = "shops"

urlpatterns = [
    path("", views.shop_list, name="list"),
    path("mine/", views.shop_edit, name="edit"),
    path("<slug:slug>/", views.shop_detail, name="detail"),
]
