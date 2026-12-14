from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from catalogue.models import Categorie, Formation
from comptes.models import Role
from comptes.tests import creer
from cours.models import Inscription, Lecon, Module, SuiviLecon
from evaluations.models import Devoir, Question, Quiz, Remise, Reponse, ResultatQuiz
from messagerie.models import Notification


class FormateurBase(TestCase):
    def setUp(self):
        self.formateur = creer("f@t.dz", Role.FORMATEUR)
        self.autre = creer("f2@t.dz", Role.FORMATEUR)
        self.admin = creer("admin@t.dz", Role.ADMINISTRATEUR)
        self.a = creer("a@t.dz", Role.APPRENANT)
        self.cat = Categorie.objects.create(nom="C")
        self.formation = Formation.objects.create(titre="Ma formation", duree=10, formateur=self.formateur, categorie=self.cat)
        self.client.force_login(self.formateur)

    def avec_contenu(self):
        self.module = Module.objects.create(formation=self.formation, titre="M1", ordre=1)
        self.lecon = Lecon.objects.create(module=self.module, titre="L1", type_contenu="VIDEO", ordre=1)


class AccesTests(FormateurBase):
    def test_roles(self):
        for utilisateur, code in [(self.a, 403), (self.admin, 403)]:
            self.client.force_login(utilisateur)
            self.assertEqual(self.client.get(reverse("formateur:evaluations")).status_code, code)
        self.client.logout()
        self.assertEqual(self.client.get(reverse("formateur:evaluations")).status_code, 302)

    def test_formation_d_un_autre_formateur_introuvable(self):
        self.client.force_login(self.autre)
        for nom in ("contenu", "formation_modifier", "module_creer", "lecon_creer"):
            self.assertEqual(self.client.get(reverse(f"formateur:{nom}", args=[self.formation.pk])).status_code, 404, nom)
        self.assertEqual(self.client.post(reverse("formateur:formation_soumettre", args=[self.formation.pk])).status_code, 404)


class FormationTests(FormateurBase):
    def test_creation_en_brouillon(self):
        reponse = self.client.post(reverse("formateur:formation_creer"), {"titre": "Nouvelle", "description": "d", "niveau": "DEBUTANT", "duree": 12, "categorie": self.cat.pk})
        formation = Formation.objects.get(titre="Nouvelle")
        self.assertRedirects(reponse, reverse("formateur:contenu", args=[formation.pk]))
        self.assertEqual((formation.statut, formation.formateur), ("BROUILLON", self.formateur))

    def test_duree_invalide(self):
        reponse = self.client.post(reverse("formateur:formation_creer"), {"titre": "X", "niveau": "DEBUTANT", "duree": 0, "categorie": self.cat.pk})
        self.assertEqual(reponse.status_code, 200)
        self.assertFalse(Formation.objects.filter(titre="X").exists())

    def test_modification_possible_en_brouillon_et_publiee_pas_pendant_la_validation(self):
        Formation.objects.filter(pk=self.formation.pk).update(statut="PUBLIEE")
        self.assertContains(self.client.get(reverse("formateur:formation_modifier", args=[self.formation.pk])), "Image de couverture")
        Formation.objects.filter(pk=self.formation.pk).update(statut="BROUILLON")

    def test_modification_seulement_en_brouillon(self):
        url = reverse("formateur:formation_modifier", args=[self.formation.pk])
        self.client.post(url, {"titre": "Renommée", "niveau": "AVANCE", "duree": 15, "categorie": self.cat.pk})
        self.formation.refresh_from_db()
        self.assertEqual(self.formation.titre, "Renommée")
        Formation.objects.filter(pk=self.formation.pk).update(statut="EN_ATTENTE")
        self.assertRedirects(self.client.get(url), reverse("formateur:contenu", args=[self.formation.pk]))

    def test_soumission_exige_une_lecon(self):
        url = reverse("formateur:formation_soumettre", args=[self.formation.pk])
        self.client.post(url)
        self.formation.refresh_from_db()
        self.assertEqual(self.formation.statut, "BROUILLON")
        self.avec_contenu()
        self.client.post(url)
        self.formation.refresh_from_db()
        self.assertEqual(self.formation.statut, "EN_ATTENTE")
        self.assertTrue(Notification.objects.filter(utilisateur=self.admin, type="FORMATION_A_VALIDER").exists())

    def test_contenu_verrouille_pendant_la_validation(self):
        self.avec_contenu()
        Formation.objects.filter(pk=self.formation.pk).update(statut="EN_ATTENTE")
        reponse = self.client.post(reverse("formateur:module_creer", args=[self.formation.pk]), {"titre": "Nouveau", "ordre": 2})
        self.assertRedirects(reponse, reverse("formateur:contenu", args=[self.formation.pk]))
        self.assertEqual(self.formation.modules.count(), 1)


class ContenuTests(FormateurBase):
    def setUp(self):
        super().setUp()
        self.avec_contenu()

    def test_module_ordre_unique(self):
        url = reverse("formateur:module_creer", args=[self.formation.pk])
        self.assertContains(self.client.post(url, {"titre": "Doublon", "ordre": 1}), "déjà ce numéro")
        self.client.post(url, {"titre": "M2", "ordre": 2})
        self.assertEqual(self.formation.modules.count(), 2)

    def test_lecon_creation_et_ordre_unique(self):
        url = reverse("formateur:lecon_creer", args=[self.formation.pk])
        donnees = {"titre": "L2", "module": self.module.pk, "type_contenu": "PDF", "ordre": 2}
        self.client.post(url, donnees)
        self.assertEqual(self.module.lecons.count(), 2)
        reponse = self.client.post(url, {**donnees, "titre": "Doublon"})
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(self.module.lecons.count(), 2)

    def test_lecon_preremplie_depuis_le_module(self):
        page = self.client.get(reverse("formateur:lecon_creer", args=[self.formation.pk]), {"module": self.module.pk})
        self.assertContains(page, f'value="{self.module.pk}" selected')

    def test_suppression_lecon_recalcule_la_progression(self):
        autre = Lecon.objects.create(module=self.module, titre="L2", type_contenu="PDF", ordre=2)
        ins = Inscription.objects.create(apprenant=self.a, formation=self.formation)
        SuiviLecon.objects.create(inscription=ins, lecon=self.lecon, terminee=True)
        ins.recalculer_progression()
        self.assertEqual(ins.progression, Decimal("50.00"))
        self.assertContains(self.client.get(reverse("formateur:lecon_supprimer", args=[autre.pk])), "Confirmation")
        self.assertTrue(Lecon.objects.filter(pk=autre.pk).exists())  # GET ne supprime rien
        self.client.post(reverse("formateur:lecon_supprimer", args=[autre.pk]))
        ins.refresh_from_db()
        self.assertEqual(ins.progression, Decimal("100.00"))

    def test_suppression_module(self):
        self.client.post(reverse("formateur:module_supprimer", args=[self.module.pk]))
        self.assertFalse(Module.objects.exists())

    def test_page_contenu(self):
        page = self.client.get(reverse("formateur:contenu", args=[self.formation.pk]))
        for texte in ("Module 1 : M1", "Leçon 1 : L1", "+ Ajouter un quiz", "+ Ajouter un devoir", "Soumettre pour validation"):
            self.assertContains(page, texte)


class EvaluationsFormateurTests(FormateurBase):
    def setUp(self):
        super().setUp()
        self.avec_contenu()

    def creer_quiz(self, **extra):
        donnees = {"titre": "Quiz 1", "type_quiz": "MODULE", "module": self.module.pk, "duree": 10, "note_minimale": 10, **extra}
        return self.client.post(reverse("formateur:quiz_creer") + f"?formation={self.formation.pk}", donnees)

    def test_quiz_de_module(self):
        self.creer_quiz()
        quiz = Quiz.objects.get()
        self.assertEqual((quiz.statut, quiz.module), ("BROUILLON", self.module))

    def test_quiz_de_module_exige_un_module(self):
        reponse = self.creer_quiz(module="")
        self.assertContains(reponse, "Choisissez le module")
        self.assertFalse(Quiz.objects.exists())

    def test_examen_final_unique_et_sans_module(self):
        self.creer_quiz(titre="Examen", type_quiz="EXAMEN_FINAL", module=self.module.pk)
        examen = Quiz.objects.get()
        self.assertIsNone(examen.module)
        reponse = self.creer_quiz(titre="Autre examen", type_quiz="EXAMEN_FINAL", module="")
        self.assertContains(reponse, "déjà un examen final")
        self.assertEqual(Quiz.objects.count(), 1)

    def test_creation_depuis_un_module_prerempli(self):
        page = self.client.get(reverse("formateur:quiz_creer"), {"module": self.module.pk})
        self.assertContains(page, f'value="{self.module.pk}" selected')

    def test_questions_et_publication(self):
        self.creer_quiz()
        quiz = Quiz.objects.get()
        publier = reverse("formateur:quiz_publier", args=[quiz.pk])
        self.client.post(publier)
        quiz.refresh_from_db()
        self.assertEqual(quiz.statut, "BROUILLON")  # pas de question : refus
        url = reverse("formateur:quiz_questions", args=[quiz.pk])
        self.client.post(url, {"enonce": "2+2 ?", "reponse1": "3", "reponse2": "4", "reponse3": "", "reponse4": "", "bonne": "2"})
        question = Question.objects.get()
        self.assertEqual(list(question.reponses.values_list("texte", "est_correcte").order_by("id")), [("3", False), ("4", True)])
        self.client.post(publier)
        quiz.refresh_from_db()
        self.assertEqual(quiz.statut, "PUBLIE")
        self.client.post(publier)
        quiz.refresh_from_db()
        self.assertEqual(quiz.statut, "BROUILLON")

    def test_bonne_reponse_vide_refusee(self):
        self.creer_quiz()
        quiz = Quiz.objects.get()
        reponse = self.client.post(reverse("formateur:quiz_questions", args=[quiz.pk]), {"enonce": "Q", "reponse1": "a", "reponse2": "b", "bonne": "3"})
        self.assertContains(reponse, "doit être renseignée")
        self.assertFalse(Question.objects.exists())

    def test_quiz_d_un_autre_formateur_introuvable(self):
        self.creer_quiz()
        self.client.force_login(self.autre)
        self.assertEqual(self.client.get(reverse("formateur:quiz_questions", args=[Quiz.objects.get().pk])).status_code, 404)

    def test_devoir_creation_publication_suppression(self):
        limite = (timezone.now() + timedelta(days=7)).strftime("%Y-%m-%dT%H:%M")
        self.client.post(reverse("formateur:devoir_creer") + f"?module={self.module.pk}", {"titre": "Devoir 1", "module": self.module.pk, "consigne": "Faire", "date_limite": limite, "bareme": 20, "format_accepte": "PDF"})
        devoir = Devoir.objects.get()
        self.assertEqual(devoir.statut, "BROUILLON")
        self.client.post(reverse("formateur:devoir_publier", args=[devoir.pk]))
        devoir.refresh_from_db()
        self.assertEqual(devoir.statut, "PUBLIE")
        Remise.objects.create(devoir=devoir, apprenant=self.a, fichier="x.pdf")
        self.client.post(reverse("formateur:devoir_supprimer", args=[devoir.pk]))
        self.assertTrue(Devoir.objects.exists())  # devoir déjà rendu : suppression refusée
        Remise.objects.all().delete()
        self.client.post(reverse("formateur:devoir_supprimer", args=[devoir.pk]))
        self.assertFalse(Devoir.objects.exists())

    def test_liste_des_evaluations_et_filtres(self):
        self.creer_quiz()
        Devoir.objects.create(titre="Devoir X", module=self.module)
        page = self.client.get(reverse("formateur:evaluations"))
        self.assertContains(page, "Quiz 1")
        self.assertContains(page, "Devoir X")
        self.assertNotContains(self.client.get(reverse("formateur:evaluations"), {"type": "quiz"}), "Devoir X")
        self.assertNotContains(self.client.get(reverse("formateur:evaluations"), {"type": "devoir"}), "Quiz 1")


class CorrectionsEtSuiviTests(FormateurBase):
    def setUp(self):
        super().setUp()
        self.avec_contenu()
        self.devoir = Devoir.objects.create(titre="Devoir 1", module=self.module, statut="PUBLIE")
        self.ins = Inscription.objects.create(apprenant=self.a, formation=self.formation)
        self.remise = Remise.objects.create(devoir=self.devoir, apprenant=self.a, fichier="remises/x.pdf")

    def test_liste_a_corriger_puis_correction(self):
        self.assertContains(self.client.get(reverse("formateur:corrections")), "À corriger")
        reponse = self.client.post(reverse("formateur:correction", args=[self.remise.pk]), {"note": "17.5", "commentaire": "Très bien"})
        self.assertRedirects(reponse, reverse("formateur:corrections"))
        self.remise.refresh_from_db()
        self.assertEqual((self.remise.note, self.remise.commentaire), (Decimal("17.50"), "Très bien"))
        self.assertTrue(Notification.objects.filter(utilisateur=self.a, type="DEVOIR_NOTE").exists())
        self.assertNotContains(self.client.get(reverse("formateur:corrections")), "Corriger</a>")
        self.assertContains(self.client.get(reverse("formateur:corrections"), {"statut": "corrigees"}), "17,5")

    def test_note_invalide(self):
        for note in ("25", "-1", ""):
            self.client.post(reverse("formateur:correction", args=[self.remise.pk]), {"note": note, "commentaire": ""})
            self.remise.refresh_from_db()
            self.assertIsNone(self.remise.note, note)

    def test_correction_d_un_autre_formateur_introuvable(self):
        self.client.force_login(self.autre)
        self.assertEqual(self.client.get(reverse("formateur:correction", args=[self.remise.pk])).status_code, 404)

    def test_suivi_liste_filtre_et_detail(self):
        quiz = Quiz.objects.create(titre="Q", formation=self.formation, module=self.module, statut="PUBLIE")
        ResultatQuiz.objects.create(apprenant=self.a, quiz=quiz, note=Decimal("14"), reussi=True)
        page = self.client.get(reverse("formateur:suivi"))
        self.assertContains(page, "Prenom Nom")
        self.assertContains(page, "14/20")
        self.assertNotContains(self.client.get(reverse("formateur:suivi"), {"q": "zzz"}), "Prenom Nom")
        detail = self.client.get(reverse("formateur:suivi_detail", args=[self.ins.pk]))
        self.assertContains(detail, "Devoir 1")
        self.assertContains(detail, "Envoyer un message")
        self.client.force_login(self.autre)
        self.assertEqual(self.client.get(reverse("formateur:suivi_detail", args=[self.ins.pk])).status_code, 404)

    def test_dashboard_et_navigation(self):
        page = self.client.get(reverse("tableau_bord:formateur"))
        for texte in ("Ma formation", "+ Nouvelle formation", "Évaluations", "Corrections", "Suivi"):
            self.assertContains(page, texte)
