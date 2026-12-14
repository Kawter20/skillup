from django.test import TestCase
from django.urls import reverse

from catalogue.models import Categorie, Formation
from comptes.models import Role
from comptes.tests import creer
from cours.models import Inscription

from .models import Message, Notification
from .services import destinataires_autorises


class MessagerieBase(TestCase):
    def setUp(self):
        self.admin = creer("admin@t.dz", Role.ADMINISTRATEUR)
        self.formateur = creer("f@t.dz", Role.FORMATEUR)
        self.autre_formateur = creer("f2@t.dz", Role.FORMATEUR)
        self.a = creer("a@t.dz", Role.APPRENANT)
        self.b = creer("b@t.dz", Role.APPRENANT)
        formation = Formation.objects.create(titre="F", duree=5, statut="PUBLIEE", formateur=self.formateur, categorie=Categorie.objects.create(nom="C"))
        Inscription.objects.create(apprenant=self.a, formation=formation)


class DestinatairesTests(MessagerieBase):
    def emails(self, utilisateur):
        return sorted(destinataires_autorises(utilisateur).values_list("email", flat=True))

    def test_apprenant(self):
        self.assertEqual(self.emails(self.a), ["admin@t.dz", "f@t.dz"])  # son formateur + l'administrateur, pas les autres apprenants

    def test_formateur(self):
        self.assertEqual(self.emails(self.formateur), ["a@t.dz", "admin@t.dz"])  # ses apprenants + l'administrateur

    def test_administrateur_voit_tout_le_monde_sauf_les_suspendus(self):
        self.b.statut = "SUSPENDU"; self.b.save()
        self.assertEqual(self.emails(self.admin), ["a@t.dz", "f2@t.dz", "f@t.dz"])


class EnvoiTests(MessagerieBase):
    def test_envoyer_cree_message_et_notification(self):
        self.client.force_login(self.a)
        reponse = self.client.post(reverse("messagerie:nouveau"), {"destinataire": self.formateur.pk, "sujet": "Question", "contenu": "Bonjour"})
        self.assertRedirects(reponse, reverse("messagerie:conversation", args=[self.formateur.pk]))
        message = Message.objects.get()
        self.assertEqual((message.expediteur, message.destinataire, message.lu), (self.a, self.formateur, False))
        self.assertTrue(Notification.objects.filter(utilisateur=self.formateur, type="NOUVEAU_MESSAGE").exists())

    def test_destinataire_non_autorise_refuse(self):
        self.client.force_login(self.a)
        reponse = self.client.post(reverse("messagerie:nouveau"), {"destinataire": self.b.pk, "contenu": "Salut"})
        self.assertEqual(reponse.status_code, 200)
        self.assertFalse(Message.objects.exists())

    def test_message_vide_refuse(self):
        self.client.force_login(self.a)
        reponse = self.client.post(reverse("messagerie:nouveau"), {"destinataire": self.formateur.pk, "contenu": "   "})
        self.assertContains(reponse, "Ce champ est obligatoire")
        self.assertFalse(Message.objects.exists())

    def test_anonyme_redirige(self):
        self.assertEqual(self.client.get(reverse("messagerie:boite")).status_code, 302)


class ConversationTests(MessagerieBase):
    def setUp(self):
        super().setUp()
        Message.objects.create(expediteur=self.a, destinataire=self.formateur, contenu="Question sur le module 2")

    def test_lecture_marque_comme_lu_et_compteur(self):
        self.client.force_login(self.formateur)
        self.assertContains(self.client.get(reverse("messagerie:boite")), "Question sur le module 2")
        self.assertEqual(self.formateur.messages_recus.filter(lu=False).count(), 1)
        self.assertContains(self.client.get(reverse("messagerie:conversation", args=[self.a.pk])), "Question sur le module 2")
        self.assertEqual(self.formateur.messages_recus.filter(lu=False).count(), 0)

    def test_repondre(self):
        self.client.force_login(self.formateur)
        self.client.post(reverse("messagerie:conversation", args=[self.a.pk]), {"contenu": "Regardez la leçon 3"})
        self.assertEqual(Message.objects.count(), 2)
        self.assertTrue(Message.objects.filter(expediteur=self.formateur, destinataire=self.a).exists())

    def test_sans_relation_pas_de_conversation(self):
        self.client.force_login(self.b)
        self.assertRedirects(self.client.get(reverse("messagerie:conversation", args=[self.formateur.pk])), reverse("messagerie:boite"))

    def test_un_tiers_ne_voit_pas_la_conversation(self):
        self.client.force_login(self.autre_formateur)
        reponse = self.client.get(reverse("messagerie:conversation", args=[self.a.pk]))
        self.assertRedirects(reponse, reverse("messagerie:boite"))  # aucune relation avec cet apprenant


class NotificationsTests(MessagerieBase):
    def setUp(self):
        super().setUp()
        self.n = Notification.creer(self.a, "DEVOIR_NOTE", "Votre devoir a été noté")
        self.client.force_login(self.a)

    def test_liste_et_ouverture(self):
        self.assertContains(self.client.get(reverse("messagerie:notifications")), "Votre devoir a été noté")
        reponse = self.client.get(reverse("messagerie:ouvrir_notification", args=[self.n.pk]))
        self.assertRedirects(reponse, reverse("evaluations:devoirs"))
        self.n.refresh_from_db()
        self.assertTrue(self.n.lue)

    def test_notification_d_un_autre_utilisateur(self):
        self.client.force_login(self.b)
        self.assertEqual(self.client.get(reverse("messagerie:ouvrir_notification", args=[self.n.pk])).status_code, 404)

    def test_tout_marquer_comme_lu(self):
        Notification.creer(self.a, "NOUVEAU_MESSAGE", "x")
        self.client.post(reverse("messagerie:tout_lire"))
        self.assertEqual(self.a.notifications.filter(lue=False).count(), 0)
        self.assertEqual(self.client.get(reverse("messagerie:tout_lire")).status_code, 405)
