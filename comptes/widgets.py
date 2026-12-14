from django import forms


class FichierSansLien(forms.ClearableFileInput):
    """Champ fichier qui affiche le nom du fichier actuel sans lien direct
    (les fichiers ne sont pas servis publiquement : l'accès passe par des vues protégées)."""

    template_name = "widgets/fichier_sans_lien.html"
