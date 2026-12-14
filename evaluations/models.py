from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone

from catalogue.models import Formation
from comptes.models import Role
from cours.models import Module


class StatutEvaluation(models.TextChoices):
    BROUILLON = "BROUILLON", "Brouillon"
    PUBLIE = "PUBLIE", "Publié"


class TypeQuiz(models.TextChoices):
    MODULE = "MODULE", "Quiz de module"
    EXAMEN_FINAL = "EXAMEN_FINAL", "Examen final"


class Quiz(models.Model):
    titre = models.CharField(max_length=150)
    type_quiz = models.CharField(max_length=12, choices=TypeQuiz.choices, default=TypeQuiz.MODULE)
    duree = models.PositiveIntegerField("durée (min)", blank=True, null=True)
    note_minimale = models.DecimalField(max_digits=4, decimal_places=2, default=10)
    statut = models.CharField(max_length=10, choices=StatutEvaluation.choices, default=StatutEvaluation.BROUILLON)
    formation = models.ForeignKey(Formation, on_delete=models.CASCADE, db_column="id_formation", related_name="quiz")
    module = models.ForeignKey(Module, on_delete=models.CASCADE, db_column="id_module", related_name="quiz", blank=True, null=True)

    class Meta:
        db_table = "quiz"
        verbose_name_plural = "quiz"
        constraints = [
            models.CheckConstraint(condition=models.Q(note_minimale__gte=0, note_minimale__lte=20), name="ck_quiz_note"),
            models.CheckConstraint(
                condition=(models.Q(type_quiz="MODULE", module__isnull=False)
                           | models.Q(type_quiz="EXAMEN_FINAL", module__isnull=True)),
                name="ck_quiz_module",
            ),
            # au plus un examen final par formation
            models.UniqueConstraint(fields=["formation"], condition=models.Q(type_quiz="EXAMEN_FINAL"), name="uq_quiz_examen"),
        ]

    def __str__(self):
        return self.titre

    def corriger(self, choix):
        """choix = {id_question: id_reponse}. Retourne la note sur 20."""
        questions = list(self.questions.all())
        if not questions:
            return Decimal(0)
        justes = 0
        for q in questions:
            id_reponse = choix.get(q.id)
            if id_reponse and q.reponses.filter(id=id_reponse, est_correcte=True).exists():
                justes += 1
        return (Decimal(20 * justes) / Decimal(len(questions))).quantize(Decimal("0.01"))


class Question(models.Model):
    enonce = models.TextField("énoncé")
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, db_column="id_quiz", related_name="questions")

    class Meta:
        db_table = "question"

    def __str__(self):
        return self.enonce[:60]


class Reponse(models.Model):
    texte = models.TextField()
    est_correcte = models.BooleanField(default=False)
    question = models.ForeignKey(Question, on_delete=models.CASCADE, db_column="id_question", related_name="reponses")

    class Meta:
        db_table = "reponse"
        verbose_name = "réponse"

    def __str__(self):
        return self.texte[:60]


class ResultatQuiz(models.Model):
    apprenant = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, db_column="id_apprenant",
        related_name="resultats_quiz", limit_choices_to={"role": Role.APPRENANT},
    )
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, db_column="id_quiz", related_name="resultats")
    note = models.DecimalField(max_digits=4, decimal_places=2)
    reussi = models.BooleanField()
    date = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "resultat_quiz"
        verbose_name = "résultat de quiz"
        constraints = [models.CheckConstraint(condition=models.Q(note__gte=0, note__lte=20), name="ck_resultat_note")]
        indexes = [models.Index(fields=["apprenant", "quiz"], name="idx_resultat_apprenant")]


class FormatDevoir(models.TextChoices):
    PDF = "PDF", "PDF"
    DOCX = "DOCX", "DOCX"
    ZIP = "ZIP", "ZIP"


def chemin_sujet(instance, nom_fichier):
    return f"sujets/{nom_fichier}"


class Devoir(models.Model):
    titre = models.CharField(max_length=150)
    consigne = models.TextField(blank=True, null=True)
    date_limite = models.DateTimeField(blank=True, null=True)
    bareme = models.DecimalField(max_digits=4, decimal_places=2, default=20)
    format_accepte = models.CharField(max_length=5, choices=FormatDevoir.choices, default=FormatDevoir.PDF)
    fichier_sujet = models.FileField("sujet (PDF)", upload_to=chemin_sujet, max_length=255, blank=True, null=True)
    statut = models.CharField(max_length=10, choices=StatutEvaluation.choices, default=StatutEvaluation.BROUILLON)
    module = models.ForeignKey(Module, on_delete=models.CASCADE, db_column="id_module", related_name="devoirs")

    class Meta:
        db_table = "devoir"

    def __str__(self):
        return self.titre


def chemin_remise(instance, nom_fichier):
    return f"remises/devoir_{instance.devoir_id}/{instance.apprenant_id}_{nom_fichier}"


class Remise(models.Model):
    devoir = models.ForeignKey(Devoir, on_delete=models.CASCADE, db_column="id_devoir", related_name="remises")
    apprenant = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, db_column="id_apprenant",
        related_name="remises", limit_choices_to={"role": Role.APPRENANT},
    )
    fichier = models.FileField(upload_to=chemin_remise, max_length=255)
    date_remise = models.DateTimeField(default=timezone.now)
    note = models.DecimalField(max_digits=4, decimal_places=2, blank=True, null=True)
    commentaire = models.TextField(blank=True, null=True)

    class Meta:
        db_table = "remise"
        constraints = [
            models.UniqueConstraint(fields=["devoir", "apprenant"], name="uq_remise"),
            models.CheckConstraint(condition=models.Q(note__isnull=True) | models.Q(note__gte=0, note__lte=20), name="ck_remise_note"),
        ]
