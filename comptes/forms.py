from django import forms
from django.contrib.auth.forms import AuthenticationForm, PasswordResetForm, ReadOnlyPasswordHashField
from django.contrib.auth.password_validation import validate_password

from .models import Role, StatutUtilisateur, Utilisateur


class ConnexionForm(AuthenticationForm):
    username = forms.EmailField(label="Email", widget=forms.EmailInput(attrs={"autofocus": True, "placeholder": "nom@exemple.com"}))
    password = forms.CharField(label="Mot de passe", strip=False, widget=forms.PasswordInput(attrs={"placeholder": "••••••••"}))
    error_messages = {
        "invalid_login": "Email ou mot de passe incorrect.",
        "inactive": "Ce compte est inactif.",
    }

    def confirm_login_allowed(self, user):
        if user.statut == StatutUtilisateur.SUSPENDU:
            raise forms.ValidationError("Votre compte est suspendu. Contactez l'administration.", code="suspendu")
        if not user.email_verifie:
            raise forms.ValidationError("Confirmez votre email avant de vous connecter (lien reçu par email).", code="email_non_confirme")


class InscriptionForm(forms.ModelForm):
    """Création d'un compte Apprenant ou Formateur (jamais Administrateur)."""

    role = forms.ChoiceField(
        label="Je suis",
        choices=[(Role.APPRENANT, "Apprenant"), (Role.FORMATEUR, "Formateur")],
    )
    password1 = forms.CharField(label="Mot de passe", strip=False, widget=forms.PasswordInput)
    password2 = forms.CharField(label="Confirmer le mot de passe", strip=False, widget=forms.PasswordInput)

    class Meta:
        model = Utilisateur
        fields = ["nom", "prenom", "email", "role"]

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if Utilisateur.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Un compte existe déjà avec cet email.")
        return email

    def clean(self):
        donnees = super().clean()
        p1, p2 = donnees.get("password1"), donnees.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "Les deux mots de passe doivent être identiques.")
        elif p1:
            candidat = Utilisateur(nom=donnees.get("nom", ""), prenom=donnees.get("prenom", ""), email=donnees.get("email", ""))
            try:
                validate_password(p1, candidat)
            except forms.ValidationError as erreur:
                self.add_error("password1", erreur)
        return donnees

    def save(self, commit=True):
        utilisateur = super().save(commit=False)
        utilisateur.set_password(self.cleaned_data["password1"])
        utilisateur.email_verifie = False
        if commit:
            utilisateur.save()
        return utilisateur


class ProfilForm(forms.ModelForm):
    class Meta:
        model = Utilisateur
        fields = ["nom", "prenom", "specialite"]
        labels = {"specialite": "Spécialité (formateurs)"}


# --- formulaires de l'administration Django (création / modification d'un compte) ---
class CreationAdminForm(forms.ModelForm):
    password1 = forms.CharField(label="Mot de passe", widget=forms.PasswordInput)
    password2 = forms.CharField(label="Confirmation", widget=forms.PasswordInput)

    class Meta:
        model = Utilisateur
        fields = ["email", "nom", "prenom", "role", "specialite", "statut", "email_verifie"]

    def clean_password2(self):
        if self.cleaned_data.get("password1") != self.cleaned_data.get("password2"):
            raise forms.ValidationError("Les mots de passe ne correspondent pas.")
        return self.cleaned_data["password2"]

    def save(self, commit=True):
        utilisateur = super().save(commit=False)
        utilisateur.set_password(self.cleaned_data["password1"])
        if commit:
            utilisateur.save()
        return utilisateur


class ChangementAdminForm(forms.ModelForm):
    password = ReadOnlyPasswordHashField(label="Mot de passe")

    class Meta:
        model = Utilisateur
        fields = ["email", "password", "nom", "prenom", "role", "specialite", "statut", "email_verifie"]


class DemandeReinitialisationForm(PasswordResetForm):
    """Ne propose la réinitialisation qu'aux comptes actifs (le statut remplace le champ is_active)."""

    def get_users(self, email):
        return (u for u in Utilisateur.objects.filter(email__iexact=email, statut=StatutUtilisateur.ACTIF) if u.has_usable_password())
