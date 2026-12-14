from django.urls import path

from . import views

app_name = "messagerie"

urlpatterns = [
    path("", views.boite, name="boite"),
    path("nouveau/", views.nouveau, name="nouveau"),
    path("conversation/<int:user_id>/", views.conversation, name="conversation"),
    path("notifications/", views.notifications, name="notifications"),
    path("notifications/<int:pk>/ouvrir/", views.ouvrir_notification, name="ouvrir_notification"),
    path("notifications/tout-lire/", views.tout_lire, name="tout_lire"),
]
