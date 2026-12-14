from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from catalogue.models import Categorie, Formation
from comptes.models import Role
from comptes.tests import creer

from .models import Inscription, Lecon, Module, StatutInscription, SuiviLecon


class VuesCoursTests(TestCase):
    def setUp(self):
        self.formateur = creer("f@t.dz", Role.FORMATEUR)
        self.a = creer("a@t.dz", Role.APPRENANT)
        self.b = creer("b@t.dz", Role.APPRENANT)
        cat = Categorie.objects.create(nom="C")
        self.formation = Formation.objects.create(titre="Formation A", duree=10, statut="PUBLIEE", formateur=self.formateur, categorie=cat)
        autre = Formation.objects.create(titre="Autre", duree=5, statut="PUBLIEE", formateur=self.formateur, categorie=cat)
        m1 = Module.objects.create(formation=self.formation, titre="M1", ordre=1)
        m2 = Module.objects.create(formation=self.formation, titre="M2", ordre=2)
        self.lecons = [
            Lecon.objects.create(module=m1, titre="L1", type_contenu="VIDEO", ordre=1),
            Lecon.objects.create(module=m1, titre="L2", type_contenu="PDF", ordre=2),
            Lecon.objects.create(module=m2, titre="L3", type_contenu="TEXTE", ordre=1, description="Texte"),
            Lecon.objects.create(module=m2, titre="L4", type_contenu="VIDEO", ordre=2),
        ]
        self.hors_formation = Lecon.objects.create(module=Module.objects.create(formation=autre, titre="X", ordre=1), titre="LX", type_contenu="PDF", ordre=1)
        self.ins = Inscription.objects.create(apprenant=self.a, formation=self.formation)
        self.client.force_login(self.a)

    def url(self, nom, *args):
        return reverse(f"cours:{nom}", args=[self.ins.pk, *args])

    # --- accès ---
    def test_mes_formations_et_filtre(self):
        self.assertContains(self.client.get(reverse("cours:mes_formations")), "Formation A")
        self.assertNotContains(self.client.get(reverse("cours:mes_formations"), {"statut": "TERMINEE"}), "Formation A")

    def test_roles_et_anonyme(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("cours:mes_formations")).status_code, 302)
        self.client.force_login(self.formateur)
        self.assertEqual(self.client.get(reverse("cours:mes_formations")).status_code, 403)

    def test_inscription_d_un_autre_apprenant_introuvable(self):
        self.client.force_login(self.b)
        for nom, args in [("suivi", []), ("continuer", []), ("lecon", [self.lecons[0].pk]), ("abandonner", [])]:
            self.assertEqual(self.client.get(self.url(nom, *args)).status_code, 404, nom)
        self.assertEqual(self.client.post(self.url("terminer_lecon", self.lecons[0].pk)).status_code, 404)

    def test_lecon_d_une_autre_formation_introuvable(self):
        self.assertEqual(self.client.get(self.url("lecon", self.hors_formation.pk)).status_code, 404)

    # --- suivi et leçons ---
    def test_suivi_affiche_modules_et_lecons(self):
        reponse = self.client.get(self.url("suivi"))
        for texte in ("M1", "M2", "L1", "L4", "0 leçon sur 4"):
            self.assertContains(reponse, texte)

    def test_continuer_ouvre_la_premiere_lecon_non_terminee(self):
        self.assertRedirects(self.client.get(self.url("continuer")), self.url("lecon", self.lecons[0].pk))
        SuiviLecon.objects.create(inscription=self.ins, lecon=self.lecons[0], terminee=True)
        self.assertRedirects(self.client.get(self.url("continuer")), self.url("lecon", self.lecons[1].pk))

    def test_terminer_une_lecon_met_a_jour_la_progression(self):
        reponse = self.client.post(self.url("terminer_lecon", self.lecons[0].pk))
        self.assertRedirects(reponse, self.url("lecon", self.lecons[1].pk))
        self.ins.refresh_from_db()
        self.assertEqual(self.ins.progression, Decimal("25.00"))

    def test_terminer_deux_fois_ne_compte_qu_une_fois(self):
        for _ in range(2):
            self.client.post(self.url("terminer_lecon", self.lecons[0].pk))
        self.ins.refresh_from_db()
        self.assertEqual(self.ins.progression, Decimal("25.00"))
        self.assertEqual(SuiviLecon.objects.filter(inscription=self.ins).count(), 1)

    def test_terminer_en_get_refuse(self):
        self.assertEqual(self.client.get(self.url("terminer_lecon", self.lecons[0].pk)).status_code, 405)

    def test_toutes_les_lecons_terminees(self):
        for lecon in self.lecons[:-1]:
            self.client.post(self.url("terminer_lecon", lecon.pk))
        reponse = self.client.post(self.url("terminer_lecon", self.lecons[-1].pk), follow=True)
        self.assertRedirects(reponse, self.url("suivi"))
        self.assertContains(reponse, "votre certificat est disponible")  # aucune évaluation : certificat immédiat
        self.ins.refresh_from_db()
        self.assertEqual(self.ins.progression, Decimal("100.00"))

    def test_page_lecon(self):
        reponse = self.client.get(self.url("lecon", self.lecons[2].pk))
        self.assertContains(reponse, "Leçon 3/4")
        self.assertContains(reponse, "Précédent")
        self.assertContains(reponse, "Marquer comme terminée")

    # --- abandon et réinscription ---
    def test_abandon_avec_confirmation(self):
        self.client.post(self.url("terminer_lecon", self.lecons[0].pk))
        self.assertContains(self.client.get(self.url("abandonner")), "Abandonner « Formation A » ?")
        self.ins.refresh_from_db()
        self.assertEqual(self.ins.statut, StatutInscription.EN_COURS)  # la simple visite ne change rien
        self.client.post(self.url("abandonner"))
        self.ins.refresh_from_db()
        self.assertEqual(self.ins.statut, StatutInscription.ABANDONNEE)
        self.assertEqual(self.ins.progression, Decimal("25.00"))  # progression conservée

    def test_formation_abandonnee_bloque_les_lecons(self):
        self.client.post(self.url("abandonner"))
        self.assertRedirects(self.client.get(self.url("lecon", self.lecons[0].pk)), self.url("suivi"))
        self.client.post(self.url("terminer_lecon", self.lecons[0].pk))
        self.assertFalse(SuiviLecon.objects.filter(inscription=self.ins).exists())

    def test_reinscription_reprend_la_progression(self):
        self.client.post(self.url("terminer_lecon", self.lecons[0].pk))
        self.client.post(self.url("abandonner"))
        self.client.post(self.url("reinscrire"))
        self.ins.refresh_from_db()
        self.assertEqual(self.ins.statut, StatutInscription.EN_COURS)
        self.assertEqual(self.ins.progression, Decimal("25.00"))

    def test_on_ne_reinscrit_pas_une_formation_en_cours(self):
        reponse = self.client.post(self.url("reinscrire"), follow=True)
        self.assertContains(reponse, "abandonnée")

    def test_abandon_d_une_formation_terminee_refuse(self):
        Inscription.objects.filter(pk=self.ins.pk).update(statut=StatutInscription.TERMINEE)
        reponse = self.client.post(self.url("abandonner"), follow=True)
        self.assertContains(reponse, "en cours")
        self.ins.refresh_from_db()
        self.assertEqual(self.ins.statut, StatutInscription.TERMINEE)
