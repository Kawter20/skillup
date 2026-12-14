import shutil
import tempfile
from datetime import timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from catalogue.models import Categorie, Formation
from comptes.models import Role
from comptes.tests import creer
from cours.models import Inscription, Module
from evaluations.models import Devoir

MEDIA = tempfile.mkdtemp()
PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"


def pdf(nom="sujet.pdf", contenu=PDF):
    return SimpleUploadedFile(nom, contenu, content_type="application/pdf")


class SujetPdfTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        reglage = override_settings(MEDIA_ROOT=MEDIA)
        reglage.enable()
        self.addCleanup(reglage.disable)
        self.formateur = creer("f@t.dz", Role.FORMATEUR)
        self.autre = creer("f2@t.dz", Role.FORMATEUR)
        self.admin = creer("admin@t.dz", Role.ADMINISTRATEUR)
        self.a = creer("a@t.dz", Role.APPRENANT)
        self.b = creer("b@t.dz", Role.APPRENANT)
        formation = Formation.objects.create(titre="F", duree=5, statut="PUBLIEE", formateur=self.formateur, categorie=Categorie.objects.create(nom="C"))
        self.module = Module.objects.create(formation=formation, titre="M1", ordre=1)
        Inscription.objects.create(apprenant=self.a, formation=formation)
        self.client.force_login(self.formateur)

    def donnees(self, **extra):
        limite = (timezone.now() + timedelta(days=7)).strftime("%Y-%m-%dT%H:%M")
        return {"titre": "Devoir avec sujet", "module": self.module.pk, "consigne": "Voir le PDF", "date_limite": limite, "bareme": 20, "format_accepte": "ZIP", **extra}

    def creer_devoir(self, **extra):
        return self.client.post(reverse("formateur:devoir_creer") + f"?module={self.module.pk}", self.donnees(**extra))

    def devoir_avec_sujet(self, publie=True):
        self.creer_devoir(fichier_sujet=pdf())
        devoir = Devoir.objects.get()
        if publie:
            Devoir.objects.filter(pk=devoir.pk).update(statut="PUBLIE")
            devoir.refresh_from_db()
        return devoir

    # --- téléversement par le formateur
    def test_le_formulaire_propose_de_choisir_un_pdf(self):
        page = self.client.get(reverse("formateur:devoir_creer"), {"module": self.module.pk})
        self.assertContains(page, 'type="file"')
        self.assertContains(page, "application/pdf")
        self.assertContains(page, 'enctype="multipart/form-data"')
        self.assertContains(page, "Sujet du devoir (PDF, facultatif)")

    def test_creation_avec_sujet_pdf(self):
        self.creer_devoir(fichier_sujet=pdf())
        devoir = Devoir.objects.get()
        self.assertTrue(devoir.fichier_sujet.name.startswith("sujets/"))

    def test_sujet_facultatif(self):
        self.creer_devoir()
        self.assertFalse(Devoir.objects.get().fichier_sujet)

    def test_fichier_non_pdf_refuse(self):
        reponse = self.creer_devoir(fichier_sujet=SimpleUploadedFile("sujet.docx", b"PK..."))
        self.assertContains(reponse, "doit être un fichier PDF")
        self.assertFalse(Devoir.objects.exists())

    def test_faux_pdf_refuse(self):
        reponse = self.creer_devoir(fichier_sujet=pdf("faux.pdf", b"ceci est du texte"))
        self.assertContains(reponse, "pas un vrai PDF")
        self.assertFalse(Devoir.objects.exists())

    def test_pdf_trop_gros(self):
        with override_settings(TAILLE_MAX_DEVOIR=20):
            reponse = self.creer_devoir(fichier_sujet=pdf())
        self.assertContains(reponse, "trop volumineux")

    def test_remplacement_et_retrait_du_sujet(self):
        devoir = self.devoir_avec_sujet(publie=False)
        url = reverse("formateur:devoir_modifier", args=[devoir.pk])
        self.assertContains(self.client.get(url), "Actuellement")
        self.client.post(url, self.donnees(fichier_sujet=pdf("nouveau.pdf")))
        devoir.refresh_from_db()
        self.assertIn("nouveau", devoir.fichier_sujet.name)
        self.client.post(url, self.donnees(**{"fichier_sujet-clear": "on"}))
        devoir.refresh_from_db()
        self.assertFalse(devoir.fichier_sujet)

    def test_modification_sans_nouveau_fichier_conserve_le_sujet(self):
        devoir = self.devoir_avec_sujet(publie=False)
        nom = devoir.fichier_sujet.name
        self.client.post(reverse("formateur:devoir_modifier", args=[devoir.pk]), self.donnees(titre="Renommé"))
        devoir.refresh_from_db()
        self.assertEqual((devoir.titre, devoir.fichier_sujet.name), ("Renommé", nom))

    # --- lecture par les apprenants, le formateur et l'administrateur
    def test_apprenant_inscrit_ouvre_le_sujet(self):
        devoir = self.devoir_avec_sujet()
        self.client.force_login(self.a)
        page = self.client.get(reverse("evaluations:devoir_detail", args=[devoir.pk]))
        lien = reverse("evaluations:telecharger_sujet", args=[devoir.pk])
        self.assertContains(page, "Ouvrir le sujet (PDF)")
        self.assertContains(page, lien)
        reponse = self.client.get(lien)
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse["Content-Type"], "application/pdf")
        self.assertNotIn("attachment", reponse.get("Content-Disposition", ""))  # s'ouvre dans le navigateur
        self.assertEqual(b"".join(reponse.streaming_content), PDF)

    def test_pas_de_lien_quand_il_n_y_a_pas_de_sujet(self):
        self.creer_devoir()
        Devoir.objects.update(statut="PUBLIE")
        devoir = Devoir.objects.get()
        self.client.force_login(self.a)
        self.assertNotContains(self.client.get(reverse("evaluations:devoir_detail", args=[devoir.pk])), "Ouvrir le sujet")
        self.assertEqual(self.client.get(reverse("evaluations:telecharger_sujet", args=[devoir.pk])).status_code, 404)

    def test_acces_au_sujet_selon_le_role(self):
        devoir = self.devoir_avec_sujet()
        url = reverse("evaluations:telecharger_sujet", args=[devoir.pk])
        attendus = [(self.a, 200), (self.b, 404), (self.formateur, 200), (self.autre, 403), (self.admin, 200)]
        for utilisateur, code in attendus:
            self.client.force_login(utilisateur)
            reponse = self.client.get(url)
            self.assertEqual(reponse.status_code, code, utilisateur.email)
            if code == 200:
                b"".join(reponse.streaming_content)
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 302)

    def test_sujet_d_un_devoir_non_publie_invisible_pour_l_apprenant(self):
        devoir = self.devoir_avec_sujet(publie=False)
        self.client.force_login(self.a)
        self.assertEqual(self.client.get(reverse("evaluations:telecharger_sujet", args=[devoir.pk])).status_code, 404)

    def test_indications_dans_les_pages_du_formateur(self):
        devoir = self.devoir_avec_sujet()
        self.assertContains(self.client.get(reverse("formateur:evaluations")), "Sujet PDF joint")
        self.assertContains(self.client.get(reverse("formateur:contenu", args=[self.module.formation_id])), "PDF joint")
