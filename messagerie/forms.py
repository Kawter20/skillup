from django import forms
from django.contrib.auth import get_user_model

from .services import destinataires_autorises


class MessageForm(forms.Form):
    destinataire = forms.ModelChoiceField(queryset=get_user_model().objects.none(), label="Destinataire")
    sujet = forms.CharField(label="Sujet", max_length=150, required=False)
    contenu = forms.CharField(label="Message", widget=forms.Textarea)

    def __init__(self, *args, expediteur, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["destinataire"].queryset = destinataires_autorises(expediteur)
        self.fields["destinataire"].label_from_instance = lambda u: f"{u.nom_complet} ({u.get_role_display()})"

    def clean_contenu(self):
        contenu = self.cleaned_data["contenu"].strip()
        if not contenu:
            raise forms.ValidationError("Le message ne peut pas être vide.")
        return contenu


class ReponseForm(forms.Form):
    contenu = forms.CharField(label="Votre message", widget=forms.Textarea(attrs={"rows": 3}))

    def clean_contenu(self):
        contenu = self.cleaned_data["contenu"].strip()
        if not contenu:
            raise forms.ValidationError("Le message ne peut pas être vide.")
        return contenu
