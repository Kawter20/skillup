from django import forms
from django.contrib.auth.password_validation import validate_password

from catalogue.models import Categorie
from comptes.models import Utilisateur


class UtilisateurCreationForm(forms.ModelForm):
    password = forms.CharField(label="Mot de passe temporaire", widget=forms.PasswordInput, help_text="L'utilisateur pourra le changer avec « Mot de passe oublié ».")

    class Meta:
        model = Utilisateur
        fields = ["email", "nom", "prenom", "role", "specialite", "statut"]
        labels = {"specialite": "Spécialité (formateurs)"}

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if Utilisateur.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Un compte existe déjà avec cet email.")
        return email

    def clean_password(self):
        mot_de_passe = self.cleaned_data["password"]
        validate_password(mot_de_passe)
        return mot_de_passe

    def save(self, commit=True):
        utilisateur = super().save(commit=False)
        utilisateur.set_password(self.cleaned_data["password"])
        utilisateur.email_verifie = True  # compte créé par un administrateur
        if commit:
            utilisateur.save()
        return utilisateur


class UtilisateurEditionForm(forms.ModelForm):
    class Meta:
        model = Utilisateur
        fields = ["email", "nom", "prenom", "role", "specialite", "statut"]
        labels = {"specialite": "Spécialité (formateurs)"}

    def __init__(self, *args, courant=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.courant = courant
        if courant is not None and self.instance.pk == courant.pk:
            # un administrateur ne peut pas se retirer ses propres droits ni se suspendre
            for champ in ("role", "statut"):
                self.fields[champ].disabled = True
                self.fields[champ].help_text = "Vous ne pouvez pas modifier votre propre rôle ou statut."

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if Utilisateur.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Un compte existe déjà avec cet email.")
        return email


class CategorieForm(forms.ModelForm):
    class Meta:
        model = Categorie
        fields = ["nom"]


class RefusForm(forms.Form):
    motif = forms.CharField(label="Motif du refus", widget=forms.Textarea(attrs={"rows": 3}))

    def clean_motif(self):
        motif = self.cleaned_data["motif"].strip()
        if not motif:
            raise forms.ValidationError("Le motif du refus est obligatoire.")
        return motif
