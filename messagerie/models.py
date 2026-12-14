from django.conf import settings
from django.db import models
from django.utils import timezone


class Message(models.Model):
    expediteur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, db_column="id_expediteur", related_name="messages_envoyes")
    destinataire = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, db_column="id_destinataire", related_name="messages_recus")
    sujet = models.CharField(max_length=150, blank=True, null=True)
    contenu = models.TextField()
    date = models.DateTimeField(default=timezone.now)
    lu = models.BooleanField(default=False)

    class Meta:
        db_table = "message"
        ordering = ["date"]
        constraints = [models.CheckConstraint(condition=~models.Q(expediteur=models.F("destinataire")), name="ck_message_distincts")]
        indexes = [models.Index(fields=["destinataire", "lu"], name="idx_message_destinataire")]

    def __str__(self):
        return f"{self.expediteur} -> {self.destinataire}"


class TypeNotification(models.TextChoices):
    NOUVEAU_MESSAGE = "NOUVEAU_MESSAGE", "Nouveau message"
    DEVOIR_RENDU = "DEVOIR_RENDU", "Devoir rendu"
    DEVOIR_NOTE = "DEVOIR_NOTE", "Devoir noté"
    FORMATION_VALIDEE = "FORMATION_VALIDEE", "Formation validée"
    FORMATION_REFUSEE = "FORMATION_REFUSEE", "Formation refusée"
    FORMATION_A_VALIDER = "FORMATION_A_VALIDER", "Formation à valider"
    CERTIFICAT_DISPONIBLE = "CERTIFICAT_DISPONIBLE", "Certificat disponible"


class Notification(models.Model):
    utilisateur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, db_column="id_utilisateur", related_name="notifications")
    type = models.CharField(max_length=25, choices=TypeNotification.choices)
    contenu = models.CharField(max_length=255)
    date = models.DateTimeField(default=timezone.now)
    lue = models.BooleanField(default=False)

    class Meta:
        db_table = "notification"
        ordering = ["-date"]
        indexes = [models.Index(fields=["utilisateur", "lue"], name="idx_notification_user")]

    @classmethod
    def creer(cls, utilisateur, type_, contenu):
        return cls.objects.create(utilisateur=utilisateur, type=type_, contenu=contenu)
