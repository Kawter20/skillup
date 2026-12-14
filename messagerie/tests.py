from django.db import IntegrityError, transaction
from django.test import TestCase

from comptes.tests import creer

from .models import Message


class MessagerieTests(TestCase):
    def test_message_a_soi_meme_refuse(self):
        u = creer("a@t.dz")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Message.objects.create(expediteur=u, destinataire=u, contenu="x")

    def test_compteur_de_notifications_dans_la_navigation(self):
        from .models import Notification
        u = creer("a@t.dz")
        Notification.creer(u, "NOUVEAU_MESSAGE", "Nouveau message")
        self.client.force_login(u)
        self.assertContains(self.client.get("/espace/apprenant/"), "1 non lues")
