from django.test import TestCase
from django.urls import reverse

from comptes.models import Role
from comptes.tests import creer


class AccesParRoleTests(TestCase):
    def setUp(self):
        self.apprenant = creer("a@t.dz", Role.APPRENANT)
        self.formateur = creer("f@t.dz", Role.FORMATEUR)
        self.admin = creer("d@t.dz", Role.ADMINISTRATEUR)

    def test_anonyme_redirige_vers_connexion(self):
        for nom in ("apprenant", "formateur", "administrateur"):
            reponse = self.client.get(reverse(f"tableau_bord:{nom}"))
            self.assertEqual(reponse.status_code, 302)
            self.assertIn(reverse("comptes:connexion"), reponse["Location"])

    def test_chaque_role_ne_voit_que_son_espace(self):
        autorisations = {"apprenant": self.apprenant, "formateur": self.formateur, "administrateur": self.admin}
        for espace, utilisateur in autorisations.items():
            self.client.force_login(utilisateur)
            for cible in autorisations:
                code = self.client.get(reverse(f"tableau_bord:{cible}")).status_code
                self.assertEqual(code, 200 if cible == espace else 403, f"{espace} -> {cible}")

    def test_page_403_affichee(self):
        self.client.force_login(self.apprenant)
        reponse = self.client.get(reverse("tableau_bord:formateur"))
        self.assertContains(reponse, "Accès refusé", status_code=403)

    def test_page_404(self):
        self.assertContains(self.client.get("/page-inexistante/"), "Page introuvable", status_code=404)

    def test_administration_reservee_aux_administrateurs(self):
        self.client.force_login(self.apprenant)
        self.assertEqual(self.client.get("/admin/").status_code, 302)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get("/admin/").status_code, 200)
