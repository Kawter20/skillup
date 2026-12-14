import re

from django.core import mail
from django.test import TestCase
from django.urls import reverse

from .models import StatutUtilisateur
from .tests import MDP, creer


class MotDePasseOublieTests(TestCase):
    def demander(self, email):
        return self.client.post(reverse("comptes:mdp_demande"), {"email": email})

    def test_parcours_complet(self):
        creer("u@t.dz")
        self.assertRedirects(self.demander("u@t.dz"), reverse("comptes:mdp_envoye"))
        self.assertEqual(len(mail.outbox), 1)
        lien = re.search(r"http://\S+/comptes/reinitialiser/\S+/\S+/", mail.outbox[0].body).group(0)
        chemin = "/" + lien.split("/", 3)[3]
        reponse = self.client.get(chemin, follow=True)  # Django redirige vers l'URL « set-password »
        self.assertContains(reponse, "Nouveau mot de passe")
        reponse = self.client.post(reponse.redirect_chain[-1][0], {"new_password1": "NouveauMdp-2026", "new_password2": "NouveauMdp-2026"})
        self.assertRedirects(reponse, reverse("comptes:mdp_termine"))
        connexion = self.client.post(reverse("comptes:connexion"), {"username": "u@t.dz", "password": "NouveauMdp-2026"})
        self.assertEqual(connexion.status_code, 302)
        self.assertNotIn(MDP, "NouveauMdp-2026")

    def test_compte_suspendu_ne_recoit_rien(self):
        creer("s@t.dz", statut=StatutUtilisateur.SUSPENDU)
        self.demander("s@t.dz")
        self.assertEqual(len(mail.outbox), 0)

    def test_email_inconnu_meme_reponse_et_aucun_email(self):
        self.assertRedirects(self.demander("inconnu@t.dz"), reverse("comptes:mdp_envoye"))  # ne révèle pas si le compte existe
        self.assertEqual(len(mail.outbox), 0)

    def test_lien_invalide(self):
        reponse = self.client.get(reverse("comptes:password_reset_confirm", args=["MQ", "abc-def"]), follow=True)
        self.assertContains(reponse, "n'est plus valide")
