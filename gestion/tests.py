from django.core import mail
from django.test import TestCase
from django.urls import reverse

from catalogue.models import Categorie, Formation
from certificats.models import Certificat
from comptes.models import Role, Utilisateur
from comptes.tests import MDP, creer
from cours.models import Inscription, Module, Lecon
from messagerie.models import Notification


class GestionBase(TestCase):
    def setUp(self):
        self.admin = creer("admin@t.dz", Role.ADMINISTRATEUR)
        self.formateur = creer("f@t.dz", Role.FORMATEUR)
        self.a = creer("a@t.dz", Role.APPRENANT)
        self.cat = Categorie.objects.create(nom="Dev")
        self.formation = Formation.objects.create(titre="En attente", duree=10, statut="EN_ATTENTE", formateur=self.formateur, categorie=self.cat)
        self.client.force_login(self.admin)


class AccesTests(GestionBase):
    def test_reserve_aux_administrateurs(self):
        urls = [reverse("gestion:utilisateurs"), reverse("gestion:formations"), reverse("gestion:categories"), reverse("gestion:statistiques"), reverse("gestion:utilisateur_creer")]
        for utilisateur, code in [(self.a, 403), (self.formateur, 403), (self.admin, 200)]:
            self.client.force_login(utilisateur)
            for url in urls:
                self.assertEqual(self.client.get(url).status_code, code, f"{utilisateur.role} {url}")
        self.client.logout()
        self.assertEqual(self.client.get(urls[0]).status_code, 302)


class UtilisateursTests(GestionBase):
    def test_liste_recherche_et_filtres(self):
        self.assertContains(self.client.get(reverse("gestion:utilisateurs")), "a@t.dz")
        self.assertNotContains(self.client.get(reverse("gestion:utilisateurs"), {"role": "FORMATEUR"}), "a@t.dz")
        self.assertContains(self.client.get(reverse("gestion:utilisateurs"), {"q": "f@t"}), "f@t.dz")
        self.assertNotContains(self.client.get(reverse("gestion:utilisateurs"), {"statut": "SUSPENDU"}), "a@t.dz")

    def test_creation_d_un_compte_utilisable(self):
        reponse = self.client.post(reverse("gestion:utilisateur_creer"), {"email": "NOUVEAU@t.dz", "nom": "Nom", "prenom": "Prenom", "role": "FORMATEUR", "specialite": "Web", "statut": "ACTIF", "password": "MotDePasse-2026"})
        self.assertRedirects(reponse, reverse("gestion:utilisateurs"))
        nouveau = Utilisateur.objects.get(email="nouveau@t.dz")
        self.assertTrue(nouveau.email_verifie)
        self.client.logout()
        connexion = self.client.post(reverse("comptes:connexion"), {"username": "nouveau@t.dz", "password": "MotDePasse-2026"})
        self.assertRedirects(connexion, reverse("tableau_bord:formateur"))

    def test_creation_email_en_double_et_mot_de_passe_faible(self):
        base = {"nom": "N", "prenom": "P", "role": "APPRENANT", "statut": "ACTIF"}
        self.assertContains(self.client.post(reverse("gestion:utilisateur_creer"), {**base, "email": "a@t.dz", "password": "MotDePasse-2026"}), "existe déjà")
        self.client.post(reverse("gestion:utilisateur_creer"), {**base, "email": "faible@t.dz", "password": "123"})
        self.assertFalse(Utilisateur.objects.filter(email="faible@t.dz").exists())

    def test_modification_et_garde_fous_sur_son_propre_compte(self):
        self.client.post(reverse("gestion:utilisateur_detail", args=[self.a.pk]), {"email": "a@t.dz", "nom": "Nouveau", "prenom": "Nom", "role": "FORMATEUR", "statut": "ACTIF"})
        self.a.refresh_from_db()
        self.assertEqual((self.a.nom, self.a.role), ("Nouveau", "FORMATEUR"))
        self.client.post(reverse("gestion:utilisateur_detail", args=[self.admin.pk]), {"email": "admin@t.dz", "nom": "Admin", "prenom": "X", "role": "APPRENANT", "statut": "SUSPENDU"})
        self.admin.refresh_from_db()
        self.assertEqual((self.admin.role, self.admin.statut), ("ADMINISTRATEUR", "ACTIF"))  # rôle et statut inchangés

    def test_suspension_avec_confirmation_puis_reactivation(self):
        url = reverse("gestion:utilisateur_suspendre", args=[self.a.pk])
        self.assertContains(self.client.get(url), "Suspendre Prenom Nom ?")
        self.a.refresh_from_db()
        self.assertEqual(self.a.statut, "ACTIF")
        self.client.post(url)
        self.a.refresh_from_db()
        self.assertEqual(self.a.statut, "SUSPENDU")
        self.client.logout()
        self.assertContains(self.client.post(reverse("comptes:connexion"), {"username": "a@t.dz", "password": MDP}), "suspendu")
        self.client.force_login(self.admin)
        self.client.post(reverse("gestion:utilisateur_reactiver", args=[self.a.pk]))
        self.a.refresh_from_db()
        self.assertEqual(self.a.statut, "ACTIF")

    def test_on_ne_se_suspend_pas_soi_meme(self):
        self.client.post(reverse("gestion:utilisateur_suspendre", args=[self.admin.pk]))
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.statut, "ACTIF")

    def test_envoi_d_un_lien_de_reinitialisation(self):
        self.client.post(reverse("gestion:utilisateur_reinitialiser", args=[self.a.pk]))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["a@t.dz"])

    def test_pagination(self):
        for i in range(20):
            creer(f"u{i}@t.dz")
        page = self.client.get(reverse("gestion:utilisateurs"))
        self.assertContains(page, "Page 1 / 2")
        self.assertContains(self.client.get(reverse("gestion:utilisateurs"), {"page": 2}), "Précédent")


class ValidationTests(GestionBase):
    def test_liste_et_apercu(self):
        self.assertContains(self.client.get(reverse("gestion:formations")), "En attente")
        module = Module.objects.create(formation=self.formation, titre="Module A", ordre=1)
        Lecon.objects.create(module=module, titre="L", type_contenu="PDF", ordre=1)
        apercu = self.client.get(reverse("gestion:formation_apercu", args=[self.formation.pk]))
        self.assertContains(apercu, "Module A")
        self.assertContains(apercu, "Valider et publier")

    def test_un_brouillon_n_est_pas_visible(self):
        brouillon = Formation.objects.create(titre="Brouillon", duree=5, formateur=self.formateur, categorie=self.cat)
        self.assertEqual(self.client.get(reverse("gestion:formation_apercu", args=[brouillon.pk])).status_code, 404)

    def test_validation_publie_et_previent_le_formateur(self):
        self.client.post(reverse("gestion:formation_valider", args=[self.formation.pk]))
        self.formation.refresh_from_db()
        self.assertEqual(self.formation.statut, "PUBLIEE")
        self.assertTrue(Notification.objects.filter(utilisateur=self.formateur, type="FORMATION_VALIDEE").exists())
        self.client.logout()
        self.assertContains(self.client.get(reverse("accueil")), "En attente")  # visible dans le catalogue public

    def test_refus_exige_un_motif(self):
        url = reverse("gestion:formation_refuser", args=[self.formation.pk])
        self.client.post(url, {"motif": "   "})
        self.formation.refresh_from_db()
        self.assertEqual(self.formation.statut, "EN_ATTENTE")
        self.client.post(url, {"motif": "Contenu insuffisant"})
        self.formation.refresh_from_db()
        self.assertEqual((self.formation.statut, self.formation.motif_refus), ("BROUILLON", "Contenu insuffisant"))
        self.assertTrue(Notification.objects.filter(utilisateur=self.formateur, type="FORMATION_REFUSEE", contenu__contains="Contenu insuffisant").exists())

    def test_archivage(self):
        self.client.post(reverse("gestion:formation_valider", args=[self.formation.pk]))
        self.client.post(reverse("gestion:formation_archiver", args=[self.formation.pk]))
        self.formation.refresh_from_db()
        self.assertEqual(self.formation.statut, "ARCHIVEE")
        self.client.logout()
        self.assertNotContains(self.client.get(reverse("accueil")), "En attente")

    def test_validation_en_get_refusee(self):
        self.assertEqual(self.client.get(reverse("gestion:formation_valider", args=[self.formation.pk])).status_code, 405)

    def test_valider_une_formation_non_en_attente(self):
        Formation.objects.filter(pk=self.formation.pk).update(statut="BROUILLON")
        reponse = self.client.post(reverse("gestion:formation_valider", args=[self.formation.pk]), follow=True)
        self.assertContains(reponse, "en attente")
        self.formation.refresh_from_db()
        self.assertEqual(self.formation.statut, "BROUILLON")


class CategoriesEtStatsTests(GestionBase):
    def test_crud_categorie_et_protection(self):
        self.client.post(reverse("gestion:categories"), {"nom": "Marketing"})
        marketing = Categorie.objects.get(nom="Marketing")
        self.client.post(reverse("gestion:categorie_modifier", args=[marketing.pk]), {"nom": "Marketing digital"})
        marketing.refresh_from_db()
        self.assertEqual(marketing.nom, "Marketing digital")
        self.assertContains(self.client.post(reverse("gestion:categories"), {"nom": "Marketing digital"}), "existe déjà")  # nom unique
        self.assertContains(self.client.get(reverse("gestion:categorie_supprimer", args=[marketing.pk])), "Confirmation")
        self.client.post(reverse("gestion:categorie_supprimer", args=[marketing.pk]))
        self.assertFalse(Categorie.objects.filter(pk=marketing.pk).exists())
        self.client.post(reverse("gestion:categorie_supprimer", args=[self.cat.pk]))  # contient une formation
        self.assertTrue(Categorie.objects.filter(pk=self.cat.pk).exists())

    def test_statistiques(self):
        Formation.objects.filter(pk=self.formation.pk).update(statut="PUBLIEE")
        ins = Inscription.objects.create(apprenant=self.a, formation=self.formation)
        Certificat.objects.create(inscription=ins, code_verification="SKU-TEST")
        page = self.client.get(reverse("gestion:statistiques"))
        for texte in ("Utilisateurs", "En attente", "Inscriptions par formation publiée", "Certificats délivrés"):
            self.assertContains(page, texte)

    def test_tableau_de_bord_admin_liens(self):
        page = self.client.get(reverse("tableau_bord:administrateur"))
        for texte in ("Gérer les utilisateurs", "Validation des formations", "Voir le contenu"):
            self.assertContains(page, texte)
