from django.urls import path

from apps.catalog import views

app_name = "catalog"

urlpatterns = [
    path("", views.listing_list, name="list"),
    path("new/", views.listing_create, name="create"),
    path("mine/", views.my_listings, name="mine"),
    path("favorites/", views.favorite_list, name="favorites"),
    path("compare/", views.compare_view, name="compare"),
    path("<slug:slug>/edit/", views.listing_edit, name="edit"),
    path("<slug:slug>/delete/", views.listing_delete, name="delete"),
    path("<slug:slug>/sold/", views.listing_mark_sold, name="mark_sold"),
    path("<slug:slug>/favorite/", views.favorite_toggle, name="favorite_toggle"),
    path("<slug:slug>/price-history/", views.listing_price_history, name="price_history"),
    path("<slug:slug>/", views.listing_detail, name="detail"),
]
