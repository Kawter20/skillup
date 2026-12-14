"""Scénario complet entre les trois rôles : de la création d'une formation au certificat vérifié."""
import shutil
import tempfile

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from catalogue.models import Categorie, Formation
from certificats.models import Certificat
from comptes.models import Role
from comptes.tests import MDP, creer
from cours.models import Inscription, Lecon, Module
from evaluations.models import Devoir, Question, Quiz, Remise
from messagerie.models import Message, Notification

MEDIA = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=MEDIA)
class ScenarioCompletTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def test_du_brouillon_au_certificat(self):
        admin = creer("admin@t.dz", Role.ADMINISTRATEUR)
        creer("formateur@t.dz", Role.FORMATEUR)
        categorie = Categorie.objects.create(nom="Développement")
        formateur, apprenant, visiteur = Client(), Client(), Client()

        # --- 1. le formateur construit sa formation
        formateur.post(reverse("comptes:connexion"), {"username": "formateur@t.dz", "password": MDP})
        formateur.post(reverse("formateur:formation_creer"), {"titre": "Python pour débutants", "description": "Bases", "niveau": "DEBUTANT", "duree": 8, "categorie": categorie.pk})
        formation = Formation.objects.get()
        formateur.post(reverse("formateur:module_creer", args=[formation.pk]), {"titre": "Les bases", "ordre": 1})
        module = Module.objects.get()
        for ordre, titre in ((1, "Variables"), (2, "Boucles")):
            formateur.post(reverse("formateur:lecon_creer", args=[formation.pk]), {"titre": titre, "module": module.pk, "type_contenu": "TEXTE", "description": "Contenu", "ordre": ordre})
        formateur.post(reverse("formateur:quiz_creer") + f"?module={module.pk}", {"titre": "Quiz bases", "type_quiz": "MODULE", "module": module.pk, "note_minimale": 10})
        formateur.post(reverse("formateur:quiz_creer") + f"?formation={formation.pk}", {"titre": "Examen final", "type_quiz": "EXAMEN_FINAL", "note_minimale": 12})
        quiz, examen = Quiz.objects.get(type_quiz="MODULE"), Quiz.objects.get(type_quiz="EXAMEN_FINAL")
        for q, enonce in ((quiz, "Quel mot-clé définit une fonction ?"), (examen, "Quel type est 3.14 ?")):
            formateur.post(reverse("formateur:quiz_questions", args=[q.pk]), {"enonce": enonce, "reponse1": "def", "reponse2": "var", "bonne": "1"})
            formateur.post(reverse("formateur:quiz_publier", args=[q.pk]))
        formateur.post(reverse("formateur:devoir_creer") + f"?module={module.pk}", {"titre": "Mini-projet", "module": module.pk, "consigne": "Écrire un script", "bareme": 20, "format_accepte": "PDF"})
        devoir = Devoir.objects.get()
        formateur.post(reverse("formateur:devoir_publier", args=[devoir.pk]))

        # --- 2. soumission puis validation par l'administrateur
        formateur.post(reverse("formateur:formation_soumettre", args=[formation.pk]))
        formation.refresh_from_db()
        self.assertEqual(formation.statut, "EN_ATTENTE")
        self.assertEqual(visiteur.get(reverse("accueil")).content.decode().count("Python pour débutants"), 0)  # pas encore public
        gestionnaire = Client()
        gestionnaire.post(reverse("comptes:connexion"), {"username": "admin@t.dz", "password": MDP})
        self.assertContains(gestionnaire.get(reverse("gestion:formation_apercu", args=[formation.pk])), "Les bases")
        gestionnaire.post(reverse("gestion:formation_valider", args=[formation.pk]))
        self.assertContains(visiteur.get(reverse("accueil")), "Python pour débutants")  # maintenant dans le catalogue

        # --- 3. un visiteur crée son compte, confirme son email puis s'inscrit
        visiteur.post(reverse("comptes:inscription"), {"nom": "Amrani", "prenom": "Yacine", "email": "yacine@t.dz", "role": "APPRENANT", "password1": "MotDePasse-2026", "password2": "MotDePasse-2026"})
        lien = next(l for l in mail.outbox[-1].body.splitlines() if "/comptes/confirmer/" in l)
        visiteur.get("/" + lien.split("/", 3)[3])
        apprenant.post(reverse("comptes:connexion"), {"username": "yacine@t.dz", "password": "MotDePasse-2026"})
        apprenant.post(reverse("catalogue:inscrire", args=[formation.pk]))
        inscription = Inscription.objects.get()

        # --- 4. l'apprenant suit les leçons, passe le quiz et rend le devoir
        for lecon in Lecon.objects.order_by("module__ordre", "ordre"):
            apprenant.post(reverse("cours:terminer_lecon", args=[inscription.pk, lecon.pk]))
        inscription.refresh_from_db()
        self.assertEqual(inscription.progression, 100)
        self.assertFalse(Certificat.objects.exists())  # quiz, devoir et examen manquent encore
        bonne = lambda q: Question.objects.get(quiz=q).reponses.get(est_correcte=True).id
        apprenant.post(reverse("evaluations:passer_quiz", args=[quiz.pk]), {f"q{Question.objects.get(quiz=quiz).pk}": bonne(quiz)})
        apprenant.post(reverse("evaluations:devoir_detail", args=[devoir.pk]), {"fichier": SimpleUploadedFile("projet.pdf", b"%PDF-1.4 projet")})
        self.assertFalse(Certificat.objects.exists())  # il manque l'examen final
        apprenant.post(reverse("evaluations:passer_quiz", args=[examen.pk]), {f"q{Question.objects.get(quiz=examen).pk}": bonne(examen)})
        certificat = Certificat.objects.get()
        inscription.refresh_from_db()
        self.assertEqual(inscription.statut, "TERMINEE")

        # --- 5. le formateur corrige, l'apprenant est prévenu
        remise = Remise.objects.get()
        formateur.post(reverse("formateur:correction", args=[remise.pk]), {"note": "18", "commentaire": "Excellent"})
        self.assertTrue(Notification.objects.filter(utilisateur__email="yacine@t.dz", type="DEVOIR_NOTE").exists())
        self.assertContains(apprenant.get(reverse("evaluations:devoir_detail", args=[devoir.pk])), "Excellent")

        # --- 6. messagerie entre l'apprenant et son formateur
        apprenant.post(reverse("messagerie:nouveau"), {"destinataire": formation.formateur.pk, "sujet": "Merci", "contenu": "Merci pour la formation"})
        self.assertEqual(Message.objects.count(), 1)
        self.assertContains(formateur.get(reverse("messagerie:boite")), "Merci pour la formation")

        # --- 7. certificat : PDF téléchargé, puis vérification publique
        pdf = apprenant.get(reverse("certificats:telecharger", args=[certificat.pk]))
        self.assertTrue(pdf.content.startswith(b"%PDF"))
        verification = Client().get(reverse("certificats:verifier"), {"code": certificat.code_verification})
        self.assertContains(verification, "Certificat valide")
        self.assertContains(verification, "Yacine Amrani")
        self.assertContains(gestionnaire.get(reverse("gestion:statistiques")), "Certificats délivrés")
