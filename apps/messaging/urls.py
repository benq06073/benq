from django.urls import path

from apps.messaging import views

app_name = "messaging"

urlpatterns = [
    path("", views.inbox, name="inbox"),
    path("start/<slug:slug>/", views.start_conversation, name="start"),
    path("<int:pk>/", views.conversation_detail, name="detail"),
]
