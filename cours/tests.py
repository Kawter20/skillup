from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TestCase

from catalogue.models import Categorie, Formation
from comptes.models import Role
from comptes.tests import creer

from .models import Inscription, Lecon, Module, SuiviLecon


class CoursTests(TestCase):
    def setUp(self):
        formateur = creer("f@t.dz", Role.FORMATEUR)
        self.apprenant = creer("a@t.dz", Role.APPRENANT)
        self.formation = Formation.objects.create(titre="F", duree=10, statut="PUBLIEE", formateur=formateur, categorie=Categorie.objects.create(nom="C"))
        module = Module.objects.create(formation=self.formation, titre="M", ordre=1)
        self.lecons = [Lecon.objects.create(module=module, titre=f"L{i}", type_contenu="VIDEO", ordre=i) for i in range(1, 5)]
        self.inscription = Inscription.objects.create(apprenant=self.apprenant, formation=self.formation)

    def test_progression_calculee(self):
        for lecon in self.lecons[:3]:
            SuiviLecon.objects.create(inscription=self.inscription, lecon=lecon, terminee=True)
        self.assertEqual(self.inscription.recalculer_progression(), Decimal("75.00"))

    def test_une_seule_inscription_par_formation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Inscription.objects.create(apprenant=self.apprenant, formation=self.formation)

    def test_progression_limitee_a_100(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Inscription.objects.filter(pk=self.inscription.pk).update(progression=120)

    def test_abandon_et_reinscription(self):
        self.inscription.abandonner()
        self.assertEqual(self.inscription.statut, "ABANDONNEE")
        self.inscription.reinscrire()
        self.assertEqual(self.inscription.statut, "EN_COURS")
        with self.assertRaises(ValueError):
            self.inscription.reinscrire()
