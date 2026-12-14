from django.contrib import admin

from .models import Inscription, Lecon, Module, SuiviLecon

admin.site.register([Module, Lecon, SuiviLecon])


@admin.register(Inscription)
class InscriptionAdmin(admin.ModelAdmin):
    list_display = ("apprenant", "formation", "progression", "statut")
    list_filter = ("statut",)
