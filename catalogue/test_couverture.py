import shutil
import tempfile
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from comptes.models import Role
from comptes.tests import creer
from cours.models import Inscription

from .models import Categorie, Formation

MEDIA = tempfile.mkdtemp()


def image(nom="couverture.png", format="PNG", taille=(80, 40)):
    tampon = BytesIO()
    Image.new("RGB", taille, "purple").save(tampon, format)
    return SimpleUploadedFile(nom, tampon.getvalue(), content_type=f"image/{format.lower()}")


class CouvertureTests(TestCase):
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
        self.cat = Categorie.objects.create(nom="C")
        self.client.force_login(self.formateur)

    def donnees(self, **extra):
        return {"titre": "Avec image", "description": "d", "niveau": "DEBUTANT", "duree": 10, "categorie": self.cat.pk, **extra}

    # --- téléversement par le formateur
    def test_creation_avec_image(self):
        reponse = self.client.post(reverse("formateur:formation_creer"), self.donnees(image=image()))
        formation = Formation.objects.get()
        self.assertRedirects(reponse, reverse("formateur:contenu", args=[formation.pk]))
        self.assertTrue(formation.image.name.startswith("couvertures/"))
        self.assertTrue(formation.image.name.endswith(".png"))

    def test_formats_jpeg_et_webp_acceptes(self):
        for nom, fmt in (("a.jpg", "JPEG"), ("b.webp", "WEBP")):
            self.client.post(reverse("formateur:formation_creer"), self.donnees(titre=nom, image=image(nom, fmt)))
        self.assertEqual(Formation.objects.exclude(image="").count(), 2)

    def test_fichier_qui_n_est_pas_une_image_refuse(self):
        faux = SimpleUploadedFile("faux.png", b"ceci n'est pas une image", content_type="image/png")
        reponse = self.client.post(reverse("formateur:formation_creer"), self.donnees(image=faux))
        self.assertEqual(reponse.status_code, 200)
        self.assertFalse(Formation.objects.exists())

    def test_format_non_autorise_refuse(self):
        reponse = self.client.post(reverse("formateur:formation_creer"), self.donnees(image=image("a.gif", "GIF")))
        self.assertContains(reponse, "Format refusé")
        self.assertFalse(Formation.objects.exists())

    def test_image_trop_volumineuse(self):
        with override_settings(DATA_UPLOAD_MAX_MEMORY_SIZE=10 * 1024 * 1024):
            import formateur.forms as f
            ancien, f.TAILLE_MAX_COUVERTURE = f.TAILLE_MAX_COUVERTURE, 100
            try:
                reponse = self.client.post(reverse("formateur:formation_creer"), self.donnees(image=image(taille=(300, 300))))
            finally:
                f.TAILLE_MAX_COUVERTURE = ancien
        self.assertContains(reponse, "trop volumineuse")
        self.assertFalse(Formation.objects.exists())

    def test_remplacer_puis_supprimer_l_image(self):
        self.client.post(reverse("formateur:formation_creer"), self.donnees(image=image("v1.png")))
        formation = Formation.objects.get()
        url = reverse("formateur:formation_modifier", args=[formation.pk])
        self.assertContains(self.client.get(url), "Actuellement")
        self.client.post(url, self.donnees(image=image("v2.png")))
        formation.refresh_from_db()
        self.assertIn("v2", formation.image.name)
        self.client.post(url, self.donnees(**{"image-clear": "on"}))
        formation.refresh_from_db()
        self.assertFalse(formation.image)

    def test_modification_sans_nouvelle_image_conserve_l_ancienne(self):
        self.client.post(reverse("formateur:formation_creer"), self.donnees(image=image()))
        formation = Formation.objects.get()
        ancienne = formation.image.name
        self.client.post(reverse("formateur:formation_modifier", args=[formation.pk]), self.donnees(titre="Renommée"))
        formation.refresh_from_db()
        self.assertEqual((formation.titre, formation.image.name), ("Renommée", ancienne))

    def test_le_formulaire_ne_donne_pas_de_lien_direct_vers_le_fichier(self):
        self.client.post(reverse("formateur:formation_creer"), self.donnees(image=image()))
        formation = Formation.objects.get()
        page = self.client.get(reverse("formateur:formation_modifier", args=[formation.pk]))
        self.assertNotContains(page, 'href="/media/')

    # --- affichage et accès
    def publier(self, **extra):
        self.client.post(reverse("formateur:formation_creer"), self.donnees(image=image(), **extra))
        formation = Formation.objects.get()
        Formation.objects.filter(pk=formation.pk).update(statut="PUBLIEE")
        formation.refresh_from_db()
        return formation

    def test_couverture_publique_pour_une_formation_publiee(self):
        formation = self.publier()
        self.client.logout()
        reponse = self.client.get(reverse("catalogue:couverture", args=[formation.pk]))
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse["Content-Type"], "image/png")
        self.assertIn("public", reponse["Cache-Control"])
        self.assertTrue(b"".join(reponse.streaming_content).startswith(b"\x89PNG"))

    def test_image_affichee_dans_le_catalogue_le_detail_et_le_tableau_de_bord(self):
        formation = self.publier()
        lien = reverse("catalogue:couverture", args=[formation.pk])
        self.client.logout()
        self.assertContains(self.client.get(reverse("accueil")), lien)
        self.assertContains(self.client.get(reverse("catalogue:detail", args=[formation.pk])), lien)
        self.client.force_login(self.a)
        self.client.post(reverse("catalogue:inscrire", args=[formation.pk]))
        self.assertContains(self.client.get(reverse("tableau_bord:apprenant")), lien)
        self.assertContains(self.client.get(reverse("cours:mes_formations")), lien)

    def test_sans_image_le_bandeau_de_remplacement_est_affiche(self):
        Formation.objects.create(titre="Sans image", duree=5, statut="PUBLIEE", formateur=self.formateur, categorie=self.cat)
        self.client.logout()
        page = self.client.get(reverse("accueil"))
        self.assertContains(page, 'class="ph"')
        self.assertNotContains(page, "/couverture/")

    def test_couverture_d_une_formation_non_publiee_restreinte(self):
        formation = self.publier()
        Formation.objects.filter(pk=formation.pk).update(statut="BROUILLON")
        url = reverse("catalogue:couverture", args=[formation.pk])
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 404)             # visiteur
        for utilisateur, code in [(self.formateur, 200), (self.admin, 200), (self.autre, 404), (self.b, 404)]:
            self.client.force_login(utilisateur)
            reponse = self.client.get(url)
            self.assertEqual(reponse.status_code, code, utilisateur.email)
            if code == 200:
                self.assertIn("private", reponse["Cache-Control"])
                b"".join(reponse.streaming_content)
        Inscription.objects.create(apprenant=self.a, formation=formation)    # un apprenant inscrit la voit toujours
        self.client.force_login(self.a)
        reponse = self.client.get(url)
        self.assertEqual(reponse.status_code, 200)
        b"".join(reponse.streaming_content)

    def test_formation_sans_image_donne_404(self):
        formation = Formation.objects.create(titre="X", duree=5, statut="PUBLIEE", formateur=self.formateur, categorie=self.cat)
        self.assertEqual(self.client.get(reverse("catalogue:couverture", args=[formation.pk])).status_code, 404)
