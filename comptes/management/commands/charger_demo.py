"""Charge des données de démonstration (mêmes données que le script SQL).

Utilisation :  python manage.py charger_demo
Le mot de passe de tous les comptes de test est : Test1234!
"""
from datetime import timedelta
from decimal import Decimal
from io import BytesIO

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from PIL import Image, ImageDraw, ImageFont
from reportlab.pdfgen import canvas

from catalogue.models import Categorie, Formation, Parcours, ParcoursFormation
from certificats.models import Certificat
from comptes.models import Role, StatutUtilisateur, Utilisateur
from cours.models import Inscription, Lecon, Module, StatutInscription, SuiviLecon
from evaluations.models import Devoir, Question, Quiz, Remise, Reponse, ResultatQuiz
from messagerie.models import Message, Notification

MOT_DE_PASSE = "Test1234!"


def fabriquer_couverture(titre, couleur):
    """Image de couverture de démonstration (800 × 400) : fond coloré, bordure et titre."""
    image = Image.new("RGB", (800, 400), couleur)
    dessin = ImageDraw.Draw(image)
    dessin.rectangle([6, 6, 793, 393], outline="#111827", width=8)
    try:
        police = ImageFont.load_default(size=64)
    except TypeError:  # anciennes versions de Pillow
        police = ImageFont.load_default()
    mots, lignes, ligne = titre.split(), [], ""
    for mot in mots:
        if len(ligne + " " + mot) > 14 and ligne:
            lignes.append(ligne)
            ligne = mot
        else:
            ligne = (ligne + " " + mot).strip()
    lignes.append(ligne)
    y = 200 - 40 * len(lignes)
    for texte in lignes:
        dessin.text((50, y), texte, fill="#111827", font=police)
        y += 80
    tampon = BytesIO()
    image.save(tampon, "PNG")
    return tampon.getvalue()


def fabriquer_sujet_pdf(titre, consigne):
    """Petit sujet PDF de démonstration."""
    tampon = BytesIO()
    c = canvas.Canvas(tampon)
    c.setFont("Helvetica-Bold", 20)
    c.drawString(60, 780, "SkillUp : sujet de devoir")
    c.setFont("Helvetica-Bold", 14)
    c.drawString(60, 740, titre)
    c.setFont("Helvetica", 12)
    c.drawString(60, 705, consigne)
    c.drawString(60, 670, "Rendez votre travail au format ZIP avant la date limite.")
    c.save()
    return tampon.getvalue()


class Command(BaseCommand):
    help = "Charge les données de démonstration (comptes, formations, inscriptions...)."

    @transaction.atomic
    def handle(self, *args, **options):
        maintenant = timezone.now()

        def compte(email, nom, prenom, role, statut=StatutUtilisateur.ACTIF, verifie=True, specialite=None):
            u, cree = Utilisateur.objects.get_or_create(
                email=email,
                defaults=dict(nom=nom, prenom=prenom, role=role, statut=statut, email_verifie=verifie, specialite=specialite),
            )
            if cree:
                u.set_password(MOT_DE_PASSE)
                u.save()
            return u

        admin = compte("admin@skillup.dz", "Benali", "Karim", Role.ADMINISTRATEUR)
        samir = compte("samir.haddad@skillup.dz", "Haddad", "Samir", Role.FORMATEUR, specialite="Développement web")
        leila = compte("leila.mansouri@skillup.dz", "Mansouri", "Leila", Role.FORMATEUR, specialite="Comptabilité et gestion")
        yacine = compte("yacine.amrani@mail.dz", "Amrani", "Yacine", Role.APPRENANT)
        nadia = compte("nadia.boukhalfa@mail.dz", "Boukhalfa", "Nadia", Role.APPRENANT)
        compte("omar.cherif@mail.dz", "Cherif", "Omar", Role.APPRENANT, statut=StatutUtilisateur.SUSPENDU)
        compte("amina.djebbar@mail.dz", "Djebbar", "Amina", Role.APPRENANT, verifie=False)

        dev, compta, marketing, _elec = [Categorie.objects.get_or_create(nom=n)[0] for n in ("Développement", "Comptabilité", "Marketing", "Électricité")]

        def formation(titre, desc, niveau, duree, statut, formateur, categorie):
            return Formation.objects.get_or_create(
                titre=titre,
                defaults=dict(description=desc, niveau=niveau, duree=duree, statut=statut, formateur=formateur, categorie=categorie),
            )[0]

        html = formation("HTML et CSS", "Créer et mettre en forme des pages web.", "DEBUTANT", 20, "PUBLIEE", samir, dev)
        js = formation("JavaScript", "Programmer le comportement des pages web.", "INTERMEDIAIRE", 30, "PUBLIEE", samir, dev)
        bdd = formation("Base de données", "Concevoir et interroger une base de données.", "INTERMEDIAIRE", 25, "PUBLIEE", samir, dev)
        comptabilite = formation("Comptabilité générale", "Les bases de la comptabilité d'entreprise.", "DEBUTANT", 40, "EN_ATTENTE", leila, compta)
        marketing_f = formation("Marketing digital", "Réseaux sociaux et publicité en ligne.", "DEBUTANT", 35, "BROUILLON", leila, marketing)
        for f, titre_module, titre_lecon in ((comptabilite, "Les bases comptables", "Le bilan et le compte de résultat"), (marketing_f, "Introduction au marketing digital", "Les réseaux sociaux")):
            m = Module.objects.get_or_create(formation=f, ordre=1, defaults={"titre": titre_module})[0]
            Lecon.objects.get_or_create(module=m, ordre=1, defaults=dict(titre=titre_lecon, type_contenu="VIDEO", duree_estimee=15))

        for f, couleur in ((html, "#A78BFA"), (js, "#FDE047"), (bdd, "#86EFAC"), (comptabilite, "#F9A8D4")):
            if not f.image:
                f.image.save(f"formation_{f.pk}.png", ContentFile(fabriquer_couverture(f.titre, couleur)), save=True)

        parcours, _ = Parcours.objects.get_or_create(titre="Développeur web", defaults={"description": "Parcours complet pour devenir développeur web."})
        for ordre, f in enumerate((html, js, bdd), start=1):
            ParcoursFormation.objects.get_or_create(parcours=parcours, formation=f, defaults={"ordre": ordre})

        m1 = Module.objects.get_or_create(formation=html, ordre=1, defaults={"titre": "Introduction au HTML"})[0]
        m2 = Module.objects.get_or_create(formation=html, ordre=2, defaults={"titre": "Mise en forme avec CSS"})[0]
        m3 = Module.objects.get_or_create(formation=js, ordre=1, defaults={"titre": "Bases du langage"})[0]
        lecons_donnees = [
            (m1, 1, "Structure d'une page", "VIDEO", 12), (m1, 2, "Balises essentielles", "PDF", 20),
            (m2, 1, "Les sélecteurs CSS", "VIDEO", 15), (m2, 2, "Mise en page avec flexbox", "TEXTE", 25),
            (m3, 1, "Variables et types", "VIDEO", 18), (m3, 2, "Les fonctions", "PDF", 22),
        ]
        lecons = [Lecon.objects.get_or_create(module=m, ordre=o, defaults=dict(titre=t, type_contenu=ty, duree_estimee=d))[0] for m, o, t, ty, d in lecons_donnees]

        q1 = Quiz.objects.get_or_create(titre="Quiz : Introduction au HTML", defaults=dict(type_quiz="MODULE", duree=15, note_minimale=10, statut="PUBLIE", formation=html, module=m1))[0]
        q2 = Quiz.objects.get_or_create(titre="Examen final : HTML et CSS", defaults=dict(type_quiz="EXAMEN_FINAL", duree=45, note_minimale=12, statut="PUBLIE", formation=html))[0]
        if not q1.questions.exists():
            for quiz, enonce, bonne, fausses in [
                (q1, "Quelle balise définit un paragraphe ?", "<p>", ["<div>", "<span>"]),
                (q1, "Quelle balise crée un lien hypertexte ?", "<a>", ["<link>", "<href>"]),
                (q2, "Quelle propriété CSS change la couleur du texte ?", "color", ["font-color", "text-style"]),
            ]:
                question = Question.objects.create(quiz=quiz, enonce=enonce)
                Reponse.objects.create(question=question, texte=bonne, est_correcte=True)
                for f in fausses:
                    Reponse.objects.create(question=question, texte=f, est_correcte=False)

        devoir = Devoir.objects.get_or_create(
            titre="Créer une page de présentation", module=m2,
            defaults=dict(consigne="Réalisez une page HTML/CSS qui vous présente.", date_limite=maintenant + timedelta(days=30), bareme=20, format_accepte="ZIP", statut="PUBLIE"),
        )[0]

        if not devoir.fichier_sujet:
            devoir.fichier_sujet.save("sujet_devoir_1.pdf", ContentFile(fabriquer_sujet_pdf(devoir.titre, devoir.consigne)), save=True)

        i1 = Inscription.objects.get_or_create(apprenant=yacine, formation=html, defaults=dict(progression=Decimal("75"), statut=StatutInscription.EN_COURS))[0]
        i2 = Inscription.objects.get_or_create(apprenant=nadia, formation=html, defaults=dict(progression=Decimal("100"), statut=StatutInscription.TERMINEE, date_fin=maintenant))[0]
        i3 = Inscription.objects.get_or_create(apprenant=yacine, formation=js, defaults=dict(progression=Decimal("50"), statut=StatutInscription.ABANDONNEE))[0]
        Inscription.objects.get_or_create(apprenant=nadia, formation=js, defaults=dict(progression=Decimal("0"), statut=StatutInscription.EN_COURS))

        SuiviLecon.objects.get_or_create(inscription=i3, lecon=lecons[4], defaults=dict(terminee=True, date=maintenant))
        for inscription, faites in ((i1, 3), (i2, 4)):
            for index, lecon in enumerate(lecons[:4]):
                SuiviLecon.objects.get_or_create(inscription=inscription, lecon=lecon, defaults=dict(terminee=index < faites, date=maintenant if index < faites else None))

        if not ResultatQuiz.objects.exists():
            ResultatQuiz.objects.create(apprenant=yacine, quiz=q1, note=Decimal("14"), reussi=True)
            ResultatQuiz.objects.create(apprenant=nadia, quiz=q1, note=Decimal("16.5"), reussi=True)
            ResultatQuiz.objects.create(apprenant=nadia, quiz=q2, note=Decimal("15"), reussi=True)
        for apprenant, note, commentaire in ((nadia, Decimal("17"), "Très bon travail."), (yacine, None, None)):
            if not Remise.objects.filter(devoir=devoir, apprenant=apprenant).exists():
                Remise.objects.create(devoir=devoir, apprenant=apprenant, note=note, commentaire=commentaire,
                                      fichier=ContentFile(b"PK demo", name=f"remise_{apprenant.prenom.lower()}.zip"))
        Certificat.objects.get_or_create(inscription=i2, defaults={"code_verification": "SKU-2026-HTML-0001"})

        if not Message.objects.exists():
            Message.objects.create(expediteur=yacine, destinataire=samir, sujet="Question sur le module 2", contenu="Pouvez-vous réexpliquer les sélecteurs CSS ?", lu=True)
            Message.objects.create(expediteur=samir, destinataire=yacine, sujet="Re: Question sur le module 2", contenu="Regardez la leçon 3 puis refaites l'exercice.")
            Message.objects.create(expediteur=leila, destinataire=admin, sujet="Validation de formation", contenu="Ma formation de comptabilité est prête.")
        if not Notification.objects.exists():
            Notification.creer(samir, "DEVOIR_RENDU", "Yacine Amrani a rendu le devoir 1")
            Notification.creer(yacine, "NOUVEAU_MESSAGE", "Nouveau message de Samir Haddad")
            Notification.creer(admin, "FORMATION_A_VALIDER", "Comptabilité générale attend votre validation")

        self.stdout.write(self.style.SUCCESS(
            f"Données de démonstration chargées : {Utilisateur.objects.count()} comptes, "
            f"{Formation.objects.count()} formations, {Inscription.objects.count()} inscriptions. "
            f"Mot de passe des comptes de test : {MOT_DE_PASSE}"
        ))
