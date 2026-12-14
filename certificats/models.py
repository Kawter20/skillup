import secrets

from django.db import models
from django.utils import timezone

from cours.models import Inscription, StatutInscription


class Certificat(models.Model):
    inscription = models.OneToOneField(Inscription, on_delete=models.PROTECT, db_column="id_inscription", related_name="certificat")
    date_emission = models.DateTimeField(default=timezone.now)
    code_verification = models.CharField(max_length=40, unique=True)

    class Meta:
        db_table = "certificat"

    def __str__(self):
        return self.code_verification

    @staticmethod
    def generer_code():
        return "SKU-" + timezone.now().strftime("%Y") + "-" + secrets.token_hex(4).upper()

    @classmethod
    def emettre(cls, inscription):
        """Émet le certificat et termine l'inscription (règle vérifiée par l'application)."""
        certificat, cree = cls.objects.get_or_create(
            inscription=inscription, defaults={"code_verification": cls.generer_code()}
        )
        if cree:
            inscription.statut = StatutInscription.TERMINEE
            inscription.date_fin = timezone.now()
            inscription.save(update_fields=["statut", "date_fin"])
        return certificat
