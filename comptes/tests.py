from django.core import mail, signing
from django.test import TestCase
from django.urls import reverse

from .models import Role, StatutUtilisateur, Utilisateur
from .views import SEL_CONFIRMATION

MDP = "Test1234!"


def creer(email, role=Role.APPRENANT, **extra):
    extra.setdefault("email_verifie", True)
    return Utilisateur.objects.create_user(email, MDP, nom="Nom", prenom="Prenom", role=role, **extra)


class ConnexionTests(TestCase):
    def test_redirection_selon_le_role(self):
        for role, attendu in [(Role.APPRENANT, "tableau_bord:apprenant"), (Role.FORMATEUR, "tableau_bord:formateur"), (Role.ADMINISTRATEUR, "tableau_bord:administrateur")]:
            creer(f"{role.lower()}@t.dz", role)
            reponse = self.client.post(reverse("comptes:connexion"), {"username": f"{role.lower()}@t.dz", "password": MDP})
            self.assertRedirects(reponse, reverse(attendu))
            self.client.logout()

    def test_mauvais_mot_de_passe(self):
        creer("a@t.dz")
        reponse = self.client.post(reverse("comptes:connexion"), {"username": "a@t.dz", "password": "faux"})
        self.assertContains(reponse, "Email ou mot de passe incorrect.")

    def test_compte_suspendu_refuse(self):
        creer("s@t.dz", statut=StatutUtilisateur.SUSPENDU)
        reponse = self.client.post(reverse("comptes:connexion"), {"username": "s@t.dz", "password": MDP})
        self.assertContains(reponse, "suspendu")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_email_non_confirme_refuse(self):
        creer("n@t.dz", email_verifie=False)
        reponse = self.client.post(reverse("comptes:connexion"), {"username": "n@t.dz", "password": MDP})
        self.assertContains(reponse, "Confirmez votre email")

    def test_session_invalide_si_compte_suspendu(self):
        u = creer("x@t.dz")
        self.client.force_login(u)
        u.statut = StatutUtilisateur.SUSPENDU
        u.save()
        self.assertEqual(self.client.get(reverse("tableau_bord:apprenant")).status_code, 302)


class InscriptionTests(TestCase):
    donnees = {"nom": "Amrani", "prenom": "Yacine", "email": "y@t.dz", "role": Role.APPRENANT, "password1": "MotDePasse-2026", "password2": "MotDePasse-2026"}

    def test_creation_puis_confirmation(self):
        reponse = self.client.post(reverse("comptes:inscription"), self.donnees)
        self.assertContains(reponse, "Vérifiez votre boîte mail")
        u = Utilisateur.objects.get(email="y@t.dz")
        self.assertFalse(u.email_verifie)
        self.assertEqual(len(mail.outbox), 1)
        self.assertNotEqual(u.password, "MotDePasse-2026")  # jamais en clair
        jeton = signing.dumps(u.pk, salt=SEL_CONFIRMATION)
        self.client.get(reverse("comptes:confirmer_email", args=[jeton]))
        u.refresh_from_db()
        self.assertTrue(u.email_verifie)

    def test_role_administrateur_interdit(self):
        reponse = self.client.post(reverse("comptes:inscription"), {**self.donnees, "role": Role.ADMINISTRATEUR})
        self.assertEqual(reponse.status_code, 200)
        self.assertFalse(Utilisateur.objects.filter(email="y@t.dz").exists())

    def test_email_deja_utilise(self):
        creer("y@t.dz")
        reponse = self.client.post(reverse("comptes:inscription"), self.donnees)
        self.assertContains(reponse, "existe déjà")

    def test_lien_invalide(self):
        reponse = self.client.get(reverse("comptes:confirmer_email", args=["jeton-bidon"]))
        self.assertEqual(reponse.status_code, 400)
