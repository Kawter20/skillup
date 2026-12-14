from django.test import TestCase
from django.urls import reverse

from comptes.models import Role
from comptes.tests import creer
from cours.models import Inscription

from .models import Categorie, Formation


class CatalogueTests(TestCase):
    def setUp(self):
        self.formateur = creer("f@t.dz", Role.FORMATEUR)
        self.categorie = Categorie.objects.create(nom="Développement")
        self.publiee = Formation.objects.create(titre="HTML et CSS", duree=20, statut="PUBLIEE", formateur=self.formateur, categorie=self.categorie)
        self.brouillon = Formation.objects.create(titre="Secret", duree=10, statut="BROUILLON", formateur=self.formateur, categorie=self.categorie)
        self.apprenant = creer("a@t.dz", Role.APPRENANT)

    def test_seules_les_formations_publiees_sont_visibles(self):
        reponse = self.client.get(reverse("accueil"))
        self.assertContains(reponse, "HTML et CSS")
        self.assertNotContains(reponse, "Secret")
        self.assertEqual(self.client.get(reverse("catalogue:detail", args=[self.brouillon.pk])).status_code, 404)

    def test_recherche(self):
        self.assertContains(self.client.get(reverse("accueil"), {"q": "html"}), "HTML et CSS")
        self.assertContains(self.client.get(reverse("accueil"), {"q": "zzz"}), "Aucun résultat")

    def test_inscription_apprenant(self):
        self.client.force_login(self.apprenant)
        self.client.post(reverse("catalogue:inscrire", args=[self.publiee.pk]))
        self.assertTrue(Inscription.objects.filter(apprenant=self.apprenant, formation=self.publiee).exists())
        self.client.post(reverse("catalogue:inscrire", args=[self.publiee.pk]))  # 2e fois : pas de doublon
        self.assertEqual(Inscription.objects.filter(apprenant=self.apprenant).count(), 1)

    def test_inscription_reservee_aux_apprenants(self):
        self.client.force_login(self.formateur)
        self.assertEqual(self.client.post(reverse("catalogue:inscrire", args=[self.publiee.pk])).status_code, 403)

    def test_cycle_de_vie_formation(self):
        self.brouillon.soumettre()
        self.brouillon.refuser("Contenu insuffisant")
        self.assertEqual(self.brouillon.statut, "BROUILLON")
        self.brouillon.soumettre()
        self.brouillon.publier()
        self.assertEqual(self.brouillon.statut, "PUBLIEE")
        with self.assertRaises(ValueError):
            self.brouillon.soumettre()
