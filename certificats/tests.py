from django.test import TestCase

from catalogue.models import Categorie, Formation
from comptes.models import Role
from comptes.tests import creer
from cours.models import Inscription

from .models import Certificat


class CertificatTests(TestCase):
    def test_emission_unique_et_inscription_terminee(self):
        formateur = creer("f@t.dz", Role.FORMATEUR)
        apprenant = creer("a@t.dz", Role.APPRENANT)
        formation = Formation.objects.create(titre="F", duree=10, formateur=formateur, categorie=Categorie.objects.create(nom="C"))
        inscription = Inscription.objects.create(apprenant=apprenant, formation=formation)
        c1 = Certificat.emettre(inscription)
        c2 = Certificat.emettre(inscription)
        self.assertEqual(c1.pk, c2.pk)
        self.assertEqual(Certificat.objects.count(), 1)
        inscription.refresh_from_db()
        self.assertEqual(inscription.statut, "TERMINEE")
        self.assertTrue(c1.code_verification.startswith("SKU-"))
