from django.urls import path

from . import views

app_name = "pages"

urlpatterns = [
    path("contact/", views.contact, name="contact"),
    path("a-propos/", views.a_propos, name="a_propos"),
    path("faq/", views.faq, name="faq"),
]
