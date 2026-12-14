from django.core import mail
from django.test import TestCase
from django.urls import reverse

from catalogue.models import Categorie, Formation, Parcours, ParcoursFormation
from comptes.models import Role
from comptes.tests import creer


class PagesPubliquesTests(TestCase):
    def test_pages_statiques(self):
        for nom in ("pages:a_propos", "pages:faq", "pages:contact", "certificats:verifier", "catalogue:parcours"):
            self.assertEqual(self.client.get(reverse(nom)).status_code, 200, nom)

    def test_contact_envoie_un_email(self):
        reponse = self.client.post(reverse("pages:contact"), {"nom": "Visiteur", "email": "v@mail.dz", "sujet": "Certificat", "message": "Bonjour"}, follow=True)
        self.assertContains(reponse, "bien été envoyé")
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("Certificat", mail.outbox[0].subject)
        self.assertIn("v@mail.dz", mail.outbox[0].body)

    def test_contact_invalide(self):
        reponse = self.client.post(reverse("pages:contact"), {"nom": "V", "email": "pas-un-email", "sujet": "Autre", "message": ""})
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(len(mail.outbox), 0)

    def test_navigation_publique_et_pied_de_page(self):
        page = self.client.get(reverse("accueil"))
        for texte in ("Parcours", "À propos", "Contact", "FAQ", "Vérifier un certificat"):
            self.assertContains(page, texte)


class ParcoursTests(TestCase):
    def setUp(self):
        formateur = creer("f@t.dz", Role.FORMATEUR)
        cat = Categorie.objects.create(nom="C")
        self.publiee = Formation.objects.create(titre="Formation publiée", duree=10, statut="PUBLIEE", formateur=formateur, categorie=cat)
        self.brouillon = Formation.objects.create(titre="Formation brouillon", duree=5, statut="BROUILLON", formateur=formateur, categorie=cat)
        self.parcours = Parcours.objects.create(titre="Parcours web")
        ParcoursFormation.objects.create(parcours=self.parcours, formation=self.publiee, ordre=1)
        ParcoursFormation.objects.create(parcours=self.parcours, formation=self.brouillon, ordre=2)

    def test_liste_n_affiche_que_les_formations_publiees(self):
        page = self.client.get(reverse("catalogue:parcours"))
        self.assertContains(page, "Parcours web")
        self.assertContains(page, "Formation publiée")
        self.assertNotContains(page, "Formation brouillon")

    def test_detail(self):
        page = self.client.get(reverse("catalogue:parcours_detail", args=[self.parcours.pk]))
        self.assertContains(page, "10 h au total")
        self.assertNotContains(page, "Formation brouillon")

    def test_parcours_sans_formation_publiee_introuvable(self):
        vide = Parcours.objects.create(titre="Vide")
        self.assertEqual(self.client.get(reverse("catalogue:parcours_detail", args=[vide.pk])).status_code, 404)
        self.assertNotContains(self.client.get(reverse("catalogue:parcours")), "Vide")
