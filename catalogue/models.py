from django.conf import settings
from django.db import models

from comptes.models import Role


class Categorie(models.Model):
    nom = models.CharField(max_length=80, unique=True)

    class Meta:
        db_table = "categorie"
        verbose_name = "catégorie"
        ordering = ["nom"]

    def __str__(self):
        return self.nom


class Niveau(models.TextChoices):
    DEBUTANT = "DEBUTANT", "Débutant"
    INTERMEDIAIRE = "INTERMEDIAIRE", "Intermédiaire"
    AVANCE = "AVANCE", "Avancé"


class StatutFormation(models.TextChoices):
    BROUILLON = "BROUILLON", "Brouillon"
    EN_ATTENTE = "EN_ATTENTE", "En attente de validation"
    PUBLIEE = "PUBLIEE", "Publiée"
    ARCHIVEE = "ARCHIVEE", "Archivée"


def chemin_couverture(instance, nom_fichier):
    return f"couvertures/{nom_fichier}"


class Formation(models.Model):
    titre = models.CharField(max_length=150)
    description = models.TextField(blank=True, null=True)
    niveau = models.CharField(max_length=15, choices=Niveau.choices, default=Niveau.DEBUTANT)
    duree = models.PositiveIntegerField("durée (heures)")
    statut = models.CharField(max_length=12, choices=StatutFormation.choices, default=StatutFormation.BROUILLON)
    motif_refus = models.TextField(blank=True, null=True)
    image = models.ImageField("image de couverture", upload_to=chemin_couverture, max_length=255, blank=True, null=True)
    formateur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, db_column="id_formateur",
        related_name="formations", limit_choices_to={"role": Role.FORMATEUR},
    )
    categorie = models.ForeignKey(Categorie, on_delete=models.PROTECT, db_column="id_categorie", related_name="formations")

    class Meta:
        db_table = "formation"
        ordering = ["titre"]
        constraints = [
            models.CheckConstraint(condition=models.Q(duree__gt=0), name="ck_formation_duree"),
            models.CheckConstraint(condition=models.Q(statut__in=StatutFormation.values), name="ck_formation_statut"),
            models.CheckConstraint(condition=models.Q(niveau__in=Niveau.values), name="ck_formation_niveau"),
        ]
        indexes = [models.Index(fields=["statut"], name="idx_formation_statut")]

    def __str__(self):
        return self.titre

    # --- cycle de vie : Brouillon -> En attente -> Publiée -> Archivée ---
    def soumettre(self):
        if self.statut != StatutFormation.BROUILLON:
            raise ValueError("Seule une formation en brouillon peut être soumise.")
        self.statut = StatutFormation.EN_ATTENTE
        self.save(update_fields=["statut"])

    def publier(self):
        if self.statut != StatutFormation.EN_ATTENTE:
            raise ValueError("Seule une formation en attente peut être publiée.")
        self.statut = StatutFormation.PUBLIEE
        self.motif_refus = None
        self.save(update_fields=["statut", "motif_refus"])

    def refuser(self, motif):
        if self.statut != StatutFormation.EN_ATTENTE:
            raise ValueError("Seule une formation en attente peut être refusée.")
        if not motif:
            raise ValueError("Le motif du refus est obligatoire.")
        self.statut = StatutFormation.BROUILLON
        self.motif_refus = motif
        self.save(update_fields=["statut", "motif_refus"])

    def archiver(self):
        if self.statut != StatutFormation.PUBLIEE:
            raise ValueError("Seule une formation publiée peut être archivée.")
        self.statut = StatutFormation.ARCHIVEE
        self.save(update_fields=["statut"])


class Parcours(models.Model):
    titre = models.CharField(max_length=150)
    description = models.TextField(blank=True, null=True)
    formations = models.ManyToManyField(Formation, through="ParcoursFormation", related_name="parcours")

    class Meta:
        db_table = "parcours"
        verbose_name_plural = "parcours"

    def __str__(self):
        return self.titre


class ParcoursFormation(models.Model):
    parcours = models.ForeignKey(Parcours, on_delete=models.CASCADE, db_column="id_parcours")
    formation = models.ForeignKey(Formation, on_delete=models.CASCADE, db_column="id_formation")
    ordre = models.PositiveIntegerField()

    class Meta:
        db_table = "parcours_formation"
        ordering = ["parcours", "ordre"]
        constraints = [
            models.UniqueConstraint(fields=["parcours", "formation"], name="uq_pf_parcours_formation"),
            models.UniqueConstraint(fields=["parcours", "ordre"], name="uq_parcours_ordre"),
        ]
