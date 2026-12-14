import shutil
import tempfile
from datetime import timedelta
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from catalogue.models import Categorie, Formation
from certificats.models import Certificat
from certificats.services import conditions_manquantes
from comptes.models import Role
from comptes.tests import creer
from cours.models import Inscription, Lecon, Module, SuiviLecon
from messagerie.models import Notification

from .models import Devoir, Question, Quiz, Remise, Reponse, ResultatQuiz

MEDIA = tempfile.mkdtemp()


def pdf(nom="devoir.pdf", taille=100):
    return SimpleUploadedFile(nom, b"%PDF-1.4 " + b"x" * taille, content_type="application/pdf")


class ScenarioMixin:
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        reglage = override_settings(MEDIA_ROOT=MEDIA)  # fichiers de test dans un dossier temporaire
        reglage.enable()
        self.addCleanup(reglage.disable)
        self.formateur = creer("f@t.dz", Role.FORMATEUR)
        self.autre_formateur = creer("f2@t.dz", Role.FORMATEUR)
        self.a = creer("a@t.dz", Role.APPRENANT)
        self.b = creer("b@t.dz", Role.APPRENANT)
        self.formation = Formation.objects.create(titre="Formation A", duree=10, statut="PUBLIEE", formateur=self.formateur, categorie=Categorie.objects.create(nom="C"))
        self.module = Module.objects.create(formation=self.formation, titre="M1", ordre=1)
        self.lecon = Lecon.objects.create(module=self.module, titre="L1", type_contenu="VIDEO", ordre=1)
        self.quiz = self.fabriquer_quiz("Quiz M1", "MODULE", module=self.module, note_min=10, nb=2)
        self.examen = self.fabriquer_quiz("Examen", "EXAMEN_FINAL", module=None, note_min=12, nb=2)
        self.devoir = Devoir.objects.create(titre="Devoir 1", module=self.module, statut="PUBLIE", format_accepte="PDF", date_limite=timezone.now() + timedelta(days=5))
        self.ins = Inscription.objects.create(apprenant=self.a, formation=self.formation)
        self.client.force_login(self.a)

    def fabriquer_quiz(self, titre, type_quiz, module, note_min, nb):
        quiz = Quiz.objects.create(titre=titre, type_quiz=type_quiz, formation=self.formation, module=module, note_minimale=note_min, statut="PUBLIE")
        for i in range(nb):
            q = Question.objects.create(quiz=quiz, enonce=f"{titre} Q{i + 1}")
            Reponse.objects.create(question=q, texte="juste", est_correcte=True)
            Reponse.objects.create(question=q, texte="faux", est_correcte=False)
        return quiz

    def reponses(self, quiz, justes=True):
        donnees = {}
        for q in quiz.questions.all():
            donnees[f"q{q.id}"] = q.reponses.get(est_correcte=justes).id
        return donnees

    def terminer_lecons(self):
        SuiviLecon.objects.create(inscription=self.ins, lecon=self.lecon, terminee=True)
        self.ins.recalculer_progression()


class QuizTests(ScenarioMixin, TestCase):
    def test_passer_un_quiz_reussi(self):
        self.assertContains(self.client.get(reverse("evaluations:passer_quiz", args=[self.quiz.pk])), "Question 1 sur 2")
        reponse = self.client.post(reverse("evaluations:passer_quiz", args=[self.quiz.pk]), self.reponses(self.quiz))
        resultat = ResultatQuiz.objects.get()
        self.assertEqual(resultat.note, Decimal("20.00"))
        self.assertTrue(resultat.reussi)
        self.assertRedirects(reponse, reverse("evaluations:resultat_quiz", args=[resultat.pk]))
        page = self.client.get(reponse["Location"])
        self.assertContains(page, "Quiz réussi")
        self.assertContains(page, "Correct")

    def test_quiz_echoue_et_reessai(self):
        self.client.post(reverse("evaluations:passer_quiz", args=[self.quiz.pk]), self.reponses(self.quiz, justes=False))
        self.assertFalse(ResultatQuiz.objects.get().reussi)
        self.client.post(reverse("evaluations:passer_quiz", args=[self.quiz.pk]), self.reponses(self.quiz))
        self.assertEqual(ResultatQuiz.objects.count(), 2)  # le quiz de module peut être repassé

    def test_questions_sans_reponse_comptent_faux(self):
        self.client.post(reverse("evaluations:passer_quiz", args=[self.quiz.pk]), {})
        self.assertEqual(ResultatQuiz.objects.get().note, Decimal("0.00"))

    def test_acces_refuses(self):
        self.quiz.statut = "BROUILLON"; self.quiz.save()
        self.assertEqual(self.client.get(reverse("evaluations:passer_quiz", args=[self.quiz.pk])).status_code, 404)
        self.quiz.statut = "PUBLIE"; self.quiz.save()
        self.client.force_login(self.b)  # non inscrit
        self.assertEqual(self.client.get(reverse("evaluations:passer_quiz", args=[self.quiz.pk])).status_code, 404)
        self.client.force_login(self.formateur)
        self.assertEqual(self.client.get(reverse("evaluations:passer_quiz", args=[self.quiz.pk])).status_code, 403)

    def test_formation_abandonnee_bloque_le_quiz(self):
        self.ins.abandonner()
        self.assertEqual(self.client.get(reverse("evaluations:passer_quiz", args=[self.quiz.pk])).status_code, 404)

    def test_resultat_d_un_autre_apprenant_introuvable(self):
        self.client.post(reverse("evaluations:passer_quiz", args=[self.quiz.pk]), self.reponses(self.quiz))
        self.client.force_login(self.b)
        self.assertEqual(self.client.get(reverse("evaluations:resultat_quiz", args=[ResultatQuiz.objects.get().pk])).status_code, 404)


class ExamenTests(ScenarioMixin, TestCase):
    def test_examen_indisponible_avant_100_pour_cent(self):
        reponse = self.client.get(reverse("evaluations:passer_quiz", args=[self.examen.pk]))
        self.assertRedirects(reponse, reverse("cours:suivi", args=[self.ins.pk]))

    def test_examen_une_seule_tentative(self):
        self.terminer_lecons()
        url = reverse("evaluations:passer_quiz", args=[self.examen.pk])
        self.assertContains(self.client.get(url), "une seule tentative")
        self.client.post(url, self.reponses(self.examen, justes=False))
        self.assertEqual(ResultatQuiz.objects.count(), 1)
        reponse = self.client.get(url)
        self.assertRedirects(reponse, reverse("evaluations:resultat_quiz", args=[ResultatQuiz.objects.get().pk]))
        self.client.post(url, self.reponses(self.examen))  # un 2e envoi direct est aussi refusé
        self.assertEqual(ResultatQuiz.objects.count(), 1)


class CertificatTests(ScenarioMixin, TestCase):
    def reussir_quiz(self):
        self.client.post(reverse("evaluations:passer_quiz", args=[self.quiz.pk]), self.reponses(self.quiz))

    def rendre_devoir(self):
        self.client.post(reverse("evaluations:devoir_detail", args=[self.devoir.pk]), {"fichier": pdf()})

    def passer_examen(self):
        self.client.post(reverse("evaluations:passer_quiz", args=[self.examen.pk]), self.reponses(self.examen))

    def test_certificat_emis_quand_tout_est_fait_peu_importe_l_ordre(self):
        self.terminer_lecons(); self.reussir_quiz(); self.passer_examen()
        self.assertFalse(Certificat.objects.exists())  # il manque le devoir
        self.assertEqual(conditions_manquantes(self.ins), ["Rendre le devoir « Devoir 1 »"])
        self.rendre_devoir()
        certificat = Certificat.objects.get()
        self.ins.refresh_from_db()
        self.assertEqual(self.ins.statut, "TERMINEE")
        self.assertTrue(Notification.objects.filter(utilisateur=self.a, type="CERTIFICAT_DISPONIBLE").exists())
        self.assertEqual(certificat.inscription, self.ins)

    def test_pas_de_certificat_si_examen_echoue(self):
        self.terminer_lecons(); self.reussir_quiz(); self.rendre_devoir()
        self.client.post(reverse("evaluations:passer_quiz", args=[self.examen.pk]), self.reponses(self.examen, justes=False))
        self.assertFalse(Certificat.objects.exists())
        self.assertIn("Réussir l'examen final", conditions_manquantes(self.ins))

    def test_pas_de_certificat_sans_toutes_les_lecons(self):
        self.reussir_quiz(); self.rendre_devoir()
        self.assertFalse(Certificat.objects.exists())

    def test_telechargement_pdf(self):
        self.terminer_lecons(); self.reussir_quiz(); self.rendre_devoir(); self.passer_examen()
        certificat = Certificat.objects.get()
        reponse = self.client.get(reverse("certificats:telecharger", args=[certificat.pk]))
        self.assertEqual(reponse["Content-Type"], "application/pdf")
        self.assertTrue(reponse.content.startswith(b"%PDF"))
        self.assertContains(self.client.get(reverse("certificats:mes_certificats")), certificat.code_verification)
        self.client.force_login(self.b)
        self.assertEqual(self.client.get(reverse("certificats:telecharger", args=[certificat.pk])).status_code, 404)

    def test_verification_publique(self):
        self.terminer_lecons(); self.reussir_quiz(); self.rendre_devoir(); self.passer_examen()
        code = Certificat.objects.get().code_verification
        self.client.logout()
        self.assertContains(self.client.get(reverse("certificats:verifier"), {"code": code}), "Certificat valide")
        self.assertContains(self.client.get(reverse("certificats:verifier"), {"code": code.lower()}), "Certificat valide")
        self.assertContains(self.client.get(reverse("certificats:verifier"), {"code": "FAUX-0000"}), "Code introuvable")
        self.assertNotContains(self.client.get(reverse("certificats:verifier")), "Code introuvable")


class DevoirTests(ScenarioMixin, TestCase):
    def url(self):
        return reverse("evaluations:devoir_detail", args=[self.devoir.pk])

    def test_liste_et_detail(self):
        self.assertContains(self.client.get(reverse("evaluations:devoirs")), "Devoir 1")
        self.assertContains(self.client.get(self.url()), "Déposer mon devoir")

    def test_depot_valide(self):
        reponse = self.client.post(self.url(), {"fichier": pdf()})
        self.assertRedirects(reponse, self.url())
        remise = Remise.objects.get()
        self.assertEqual(remise.apprenant, self.a)
        self.assertTrue(Notification.objects.filter(utilisateur=self.formateur, type="DEVOIR_RENDU").exists())

    def test_format_refuse(self):
        reponse = self.client.post(self.url(), {"fichier": SimpleUploadedFile("devoir.docx", b"x")})
        self.assertContains(reponse, "Format refusé")
        self.assertFalse(Remise.objects.exists())

    def test_fichier_trop_gros(self):
        with override_settings(TAILLE_MAX_DEVOIR=50):
            reponse = self.client.post(self.url(), {"fichier": pdf(taille=500)})
        self.assertContains(reponse, "trop volumineux")

    def test_date_limite_depassee(self):
        self.devoir.date_limite = timezone.now() - timedelta(days=1); self.devoir.save()
        self.assertContains(self.client.post(self.url(), {"fichier": pdf()}), "date limite")
        self.assertFalse(Remise.objects.exists())

    def test_remplacement_puis_verrou_apres_correction(self):
        self.client.post(self.url(), {"fichier": pdf("v1.pdf")})
        self.client.post(self.url(), {"fichier": pdf("v2.pdf")})
        self.assertEqual(Remise.objects.count(), 1)
        self.assertIn("v2", Remise.objects.get().fichier.name)
        Remise.objects.update(note=Decimal("15"), commentaire="Bien")
        page = self.client.get(self.url())
        self.assertContains(page, "15")
        self.assertNotContains(page, "Remplacer mon fichier")
        self.client.post(self.url(), {"fichier": pdf("v3.pdf")})
        self.assertIn("v2", Remise.objects.get().fichier.name)  # inchangé

    def test_devoir_non_publie_ou_non_inscrit(self):
        self.client.force_login(self.b)
        self.assertEqual(self.client.get(self.url()).status_code, 404)
        self.client.force_login(self.a)
        self.devoir.statut = "BROUILLON"; self.devoir.save()
        self.assertEqual(self.client.get(self.url()).status_code, 404)

    def test_telechargement_protege(self):
        self.client.post(self.url(), {"fichier": pdf()})
        url = reverse("evaluations:telecharger_remise", args=[Remise.objects.get().pk])
        attendus = [(self.a, 200), (self.formateur, 200), (self.b, 403), (self.autre_formateur, 403), (creer("d@t.dz", Role.ADMINISTRATEUR), 200)]
        for utilisateur, code in attendus:
            self.client.force_login(utilisateur)
            reponse = self.client.get(url)
            self.assertEqual(reponse.status_code, code, utilisateur.email)
            if code == 200:
                b"".join(reponse.streaming_content)
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 302)

    def test_resultats(self):
        self.client.post(reverse("evaluations:passer_quiz", args=[self.quiz.pk]), self.reponses(self.quiz))
        page = self.client.get(reverse("evaluations:resultats"))
        self.assertContains(page, "20 / 20")
        self.assertContains(page, "Quiz M1")
