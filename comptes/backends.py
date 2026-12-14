from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend


class EmailBackend(ModelBackend):
    """Connexion par email. Le contrôle du statut (suspendu, email non confirmé)
    est fait par le formulaire de connexion afin d'afficher un message précis."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        email = kwargs.get("email", username)
        if email is None or password is None:
            return None
        Utilisateur = get_user_model()
        try:
            utilisateur = Utilisateur.objects.get(email__iexact=email.strip())
        except Utilisateur.DoesNotExist:
            Utilisateur().set_password(password)  # même durée de calcul : pas de fuite d'information
            return None
        return utilisateur if utilisateur.check_password(password) else None

    def get_user(self, user_id):
        """Une session ouverte n'est plus valide si le compte est suspendu."""
        utilisateur = super().get_user(user_id)
        if utilisateur is not None and not utilisateur.is_active:
            return None
        return utilisateur

    def user_can_authenticate(self, user):
        return True
