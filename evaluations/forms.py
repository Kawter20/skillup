import os

from django import forms
from django.conf import settings
from django.utils import timezone

from .models import Remise


class RemiseForm(forms.ModelForm):
    class Meta:
        model = Remise
        fields = ["fichier"]
        labels = {"fichier": "Fichier à déposer"}

    def __init__(self, *args, devoir=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.devoir = devoir
        self.fields["fichier"].help_text = f"Format accepté : {devoir.format_accepte} · 10 Mo maximum."

    def clean_fichier(self):
        fichier = self.cleaned_data["fichier"]
        extension = os.path.splitext(fichier.name)[1].lower().lstrip(".")
        if extension != self.devoir.format_accepte.lower():
            raise forms.ValidationError(f"Format refusé : ce devoir accepte uniquement les fichiers {self.devoir.format_accepte}.")
        if fichier.size > settings.TAILLE_MAX_DEVOIR:
            raise forms.ValidationError("Fichier trop volumineux (10 Mo maximum).")
        return fichier

    def clean(self):
        donnees = super().clean()
        if self.devoir.date_limite and timezone.now() > self.devoir.date_limite:
            raise forms.ValidationError("La date limite de ce devoir est dépassée.")
        return donnees
