from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TestCase

from catalogue.models import Categorie, Formation
from comptes.models import Role
from comptes.tests import creer
from cours.models import Module

from .models import Question, Quiz, Reponse


class EvaluationsTests(TestCase):
    def setUp(self):
        formateur = creer("f@t.dz", Role.FORMATEUR)
        self.formation = Formation.objects.create(titre="F", duree=10, formateur=formateur, categorie=Categorie.objects.create(nom="C"))
        self.module = Module.objects.create(formation=self.formation, titre="M", ordre=1)

    def test_correction_du_quiz(self):
        quiz = Quiz.objects.create(titre="Q", formation=self.formation, module=self.module)
        choix = {}
        for i in range(4):
            question = Question.objects.create(quiz=quiz, enonce=f"Q{i}")
            bonne = Reponse.objects.create(question=question, texte="bonne", est_correcte=True)
            mauvaise = Reponse.objects.create(question=question, texte="fausse")
            choix[question.id] = bonne.id if i < 3 else mauvaise.id
        self.assertEqual(quiz.corriger(choix), Decimal("15.00"))

    def test_un_seul_examen_final_par_formation(self):
        Quiz.objects.create(titre="E1", type_quiz="EXAMEN_FINAL", formation=self.formation)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Quiz.objects.create(titre="E2", type_quiz="EXAMEN_FINAL", formation=self.formation)

    def test_quiz_de_module_sans_module_refuse(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Quiz.objects.create(titre="Q", type_quiz="MODULE", formation=self.formation, module=None)
