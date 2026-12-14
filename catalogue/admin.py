from django.contrib import admin

from .models import Categorie, Formation, Parcours, ParcoursFormation


class ParcoursFormationInline(admin.TabularInline):
    model = ParcoursFormation
    extra = 1


@admin.register(Formation)
class FormationAdmin(admin.ModelAdmin):
    list_display = ("titre", "categorie", "formateur", "niveau", "duree", "statut")
    list_filter = ("statut", "niveau", "categorie")
    search_fields = ("titre",)


@admin.register(Parcours)
class ParcoursAdmin(admin.ModelAdmin):
    inlines = [ParcoursFormationInline]


admin.site.register(Categorie)
