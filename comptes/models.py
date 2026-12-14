from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models
from django.utils import timezone


class Role(models.TextChoices):
    APPRENANT = "APPRENANT", "Apprenant"
    FORMATEUR = "FORMATEUR", "Formateur"
    ADMINISTRATEUR = "ADMINISTRATEUR", "Administrateur"


class StatutUtilisateur(models.TextChoices):
    ACTIF = "ACTIF", "Actif"
    SUSPENDU = "SUSPENDU", "Suspendu"


class UtilisateurManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **champs):
        if not email:
            raise ValueError("L'email est obligatoire.")
        utilisateur = self.model(email=self.normalize_email(email).lower(), **champs)
        utilisateur.set_password(password)
        utilisateur.save(using=self._db)
        return utilisateur

    def create_superuser(self, email, password=None, **champs):
        champs.setdefault("role", Role.ADMINISTRATEUR)
        champs.setdefault("email_verifie", True)
        return self.create_user(email, password, **champs)


class Utilisateur(AbstractBaseUser):
    """Compte unique pour les trois rôles : le rôle vient du compte, pas de l'utilisateur."""

    nom = models.CharField(max_length=80)
    prenom = models.CharField(max_length=80)
    email = models.EmailField("email", max_length=150, unique=True)
    password = models.CharField("mot de passe", max_length=255, db_column="mot_de_passe")
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.APPRENANT)
    specialite = models.CharField("spécialité", max_length=100, blank=True, null=True)
    statut = models.CharField(max_length=10, choices=StatutUtilisateur.choices, default=StatutUtilisateur.ACTIF)
    email_verifie = models.BooleanField(default=False)
    date_creation = models.DateTimeField(default=timezone.now)

    objects = UtilisateurManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["nom", "prenom"]

    class Meta:
        db_table = "utilisateur"
        verbose_name = "utilisateur"
        constraints = [
            models.CheckConstraint(condition=models.Q(role__in=Role.values), name="ck_utilisateur_role"),
            models.CheckConstraint(condition=models.Q(statut__in=StatutUtilisateur.values), name="ck_utilisateur_statut"),
        ]

    def __str__(self):
        return f"{self.prenom} {self.nom}"

    # --- compte actif / rôles ---
    @property
    def is_active(self):
        return self.statut == StatutUtilisateur.ACTIF

    @property
    def nom_complet(self):
        return f"{self.prenom} {self.nom}"

    @property
    def initiales(self):
        return (self.prenom[:1] + self.nom[:1]).upper()

    @property
    def est_apprenant(self):
        return self.role == Role.APPRENANT

    @property
    def est_formateur(self):
        return self.role == Role.FORMATEUR

    @property
    def est_administrateur(self):
        return self.role == Role.ADMINISTRATEUR

    # --- compatibilité avec l'administration Django ---
    @property
    def is_staff(self):
        return self.est_administrateur and self.is_active

    @property
    def is_superuser(self):
        return self.is_staff

    def has_perm(self, perm, obj=None):
        return self.is_staff

    def has_module_perms(self, app_label):
        return self.is_staff
