from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone

from catalogue.models import Formation
from comptes.models import Role


class Module(models.Model):
    titre = models.CharField(max_length=150)
    ordre = models.PositiveIntegerField()
    formation = models.ForeignKey(Formation, on_delete=models.CASCADE, db_column="id_formation", related_name="modules")

    class Meta:
        db_table = "module"
        ordering = ["formation", "ordre"]
        constraints = [models.UniqueConstraint(fields=["formation", "ordre"], name="uq_module_ordre")]

    def __str__(self):
        return f"{self.formation} - {self.titre}"


class TypeContenu(models.TextChoices):
    VIDEO = "VIDEO", "Vidéo"
    PDF = "PDF", "PDF"
    TEXTE = "TEXTE", "Texte"


class Lecon(models.Model):
    titre = models.CharField(max_length=150)
    type_contenu = models.CharField(max_length=10, choices=TypeContenu.choices)
    url_contenu = models.CharField(max_length=255, blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    duree_estimee = models.PositiveIntegerField("durée estimée (min)", blank=True, null=True)
    ordre = models.PositiveIntegerField()
    module = models.ForeignKey(Module, on_delete=models.CASCADE, db_column="id_module", related_name="lecons")

    class Meta:
        db_table = "lecon"
        verbose_name = "leçon"
        ordering = ["module", "ordre"]
        constraints = [models.UniqueConstraint(fields=["module", "ordre"], name="uq_lecon_ordre")]

    def __str__(self):
        return self.titre


class StatutInscription(models.TextChoices):
    EN_COURS = "EN_COURS", "En cours"
    TERMINEE = "TERMINEE", "Terminée"
    ABANDONNEE = "ABANDONNEE", "Abandonnée"


class Inscription(models.Model):
    apprenant = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, db_column="id_apprenant",
        related_name="inscriptions", limit_choices_to={"role": Role.APPRENANT},
    )
    formation = models.ForeignKey(Formation, on_delete=models.PROTECT, db_column="id_formation", related_name="inscriptions")
    date_inscription = models.DateTimeField(default=timezone.now)
    progression = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    statut = models.CharField(max_length=12, choices=StatutInscription.choices, default=StatutInscription.EN_COURS)
    date_fin = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = "inscription"
        ordering = ["-date_inscription"]
        constraints = [
            models.UniqueConstraint(fields=["apprenant", "formation"], name="uq_inscription"),
            models.CheckConstraint(condition=models.Q(progression__gte=0, progression__lte=100), name="ck_inscription_progression"),
            models.CheckConstraint(condition=models.Q(statut__in=StatutInscription.values), name="ck_inscription_statut"),
        ]
        indexes = [models.Index(fields=["statut"], name="idx_inscription_statut")]

    def __str__(self):
        return f"{self.apprenant} -> {self.formation}"

    def recalculer_progression(self):
        """Progression = leçons terminées / leçons de la formation (en %)."""
        total = Lecon.objects.filter(module__formation=self.formation).count()
        faites = self.suivis.filter(terminee=True).count()
        self.progression = Decimal(faites * 100) / Decimal(total) if total else Decimal(0)
        self.progression = self.progression.quantize(Decimal("0.01"))
        self.save(update_fields=["progression"])
        return self.progression

    def abandonner(self):
        if self.statut != StatutInscription.EN_COURS:
            raise ValueError("Seule une inscription en cours peut être abandonnée.")
        self.statut = StatutInscription.ABANDONNEE
        self.save(update_fields=["statut"])

    def reinscrire(self):
        if self.statut != StatutInscription.ABANDONNEE:
            raise ValueError("Seule une inscription abandonnée peut être réactivée.")
        self.statut = StatutInscription.EN_COURS
        self.save(update_fields=["statut"])


class SuiviLecon(models.Model):
    inscription = models.ForeignKey(Inscription, on_delete=models.CASCADE, db_column="id_inscription", related_name="suivis")
    lecon = models.ForeignKey(Lecon, on_delete=models.CASCADE, db_column="id_lecon", related_name="suivis")
    terminee = models.BooleanField(default=False)
    date = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = "suivi_lecon"
        constraints = [models.UniqueConstraint(fields=["inscription", "lecon"], name="uq_suivi")]
