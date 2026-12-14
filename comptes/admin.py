from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .forms import ChangementAdminForm, CreationAdminForm
from .models import Utilisateur


@admin.register(Utilisateur)
class UtilisateurAdmin(UserAdmin):
    form = ChangementAdminForm
    add_form = CreationAdminForm
    model = Utilisateur
    list_display = ("email", "nom", "prenom", "role", "statut", "email_verifie")
    list_filter = ("role", "statut", "email_verifie")
    search_fields = ("email", "nom", "prenom")
    ordering = ("nom", "prenom")
    filter_horizontal = ()
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Identité", {"fields": ("nom", "prenom", "specialite")}),
        ("Compte", {"fields": ("role", "statut", "email_verifie")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("email", "nom", "prenom", "role", "specialite", "statut", "email_verifie", "password1", "password2")}),
    )
