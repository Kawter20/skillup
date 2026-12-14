# SkillUp : application Django (version complète)

Plateforme de formation professionnelle. Django 5.2 LTS · PostgreSQL · Python 3.10 ou plus.
Toutes les pages du design sont réalisées pour les trois rôles (apprenant, formateur, administrateur) et le public.

## Ce que fait l'application
| Espace | Fonctions |
|---|---|
| **Public** | Accueil et catalogue (recherche, filtres), détail d'une formation, parcours métiers, À propos, FAQ, formulaire de contact (envoyé par email), vérification d'un certificat par son code, création de compte avec confirmation de l'email, mot de passe oublié |
| **Apprenant** | Inscription à une formation, « Mes formations » (filtre par statut), suivi module par module, leçons (vidéo, PDF, texte) avec « Marquer comme terminée », quiz avec correction détaillée, **examen final** (une seule tentative, minuteur), devoirs (ouverture du sujet PDF, dépôt, remplacement avant correction, note et commentaire), résultats et moyenne, abandon avec confirmation et réinscription, **certificat PDF** |
| **Formateur** | Créer et modifier une formation avec son **image de couverture** (JPEG, PNG ou WebP, 3 Mo maximum), modules et leçons, quiz et questions, examen final, devoirs avec un **sujet en PDF** à joindre (le formateur le choisit sur son ordinateur), publier ou dépublier, **soumettre pour validation**, corriger les devoirs (note, commentaire, notification), suivi des apprenants avec détail |
| **Administrateur** | Utilisateurs (recherche, filtres, création, modification, suspension avec confirmation, réactivation, lien de réinitialisation), **validation des formations** (aperçu, valider, refuser avec motif, archiver), catégories, statistiques, administration Django |
| **Tous** | Messagerie interne (conversations, compteur de non lus), notifications avec cloche, profil, pages 403 et 404 |

## Règles métier appliquées
- **Une seule connexion** pour les trois rôles ; le rôle vient du compte. Compte suspendu ou email non confirmé : connexion refusée avec un message précis.
- **Certificat** : délivré automatiquement quand toutes les leçons sont terminées, les quiz de module réussis, les devoirs rendus et l'examen final réussi, quel que soit l'ordre. Il porte un code de vérification unique.
- **Examen final** : disponible à 100 % de progression, une seule tentative.
- **Cycle d'une formation** : Brouillon → En attente → Publiée → Archivée. Un refus renvoie en brouillon avec le motif. Seules les formations publiées sont visibles dans le catalogue.
- **Messagerie** : un apprenant écrit à ses formateurs et aux administrateurs ; un formateur à ses apprenants et aux administrateurs ; un administrateur à tout le monde.
- **Images et PDF** : une image de couverture est vérifiée (vraie image JPEG, PNG ou WebP, 3 Mo maximum) et affichée dans le catalogue, le détail, « Mes formations » et le tableau de bord ; sans image, un bandeau coloré la remplace. Le sujet d'un devoir doit être un vrai PDF (10 Mo maximum) ; il s'ouvre dans le navigateur, pour l'apprenant inscrit, le formateur de la formation et les administrateurs.
- **Devoirs** : format et taille (10 Mo) contrôlés, date limite respectée, téléchargement réservé à l'apprenant, à son formateur et aux administrateurs.

## Installation (Windows, invite de commandes)
```
cd C:\Users\DELL\Desktop\skillup\skillup_django
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
notepad .env
```
Dans `.env`, remplacez `votre_mot_de_passe_postgres` par le mot de passe de l'utilisateur `postgres`.

Créez la base de l'application (différente de la base `skillup` du script SQL), puis lancez :
```
set PATH=%PATH%;C:\Program Files\PostgreSQL\16\bin
set PGCLIENTENCODING=UTF8
psql -U postgres -c "CREATE DATABASE skillup_app ENCODING 'UTF8' TEMPLATE template0;"
python manage.py migrate
python manage.py charger_demo
python manage.py runserver
```
Ouvrez http://127.0.0.1:8000. En développement, les emails (confirmation, mot de passe oublié, contact) s'affichent dans le terminal du serveur.

## Mise à jour depuis la version précédente
1. Décompressez cette archive dans le même dossier en choisissant « Remplacer les fichiers » (`.env` et `venv` ne sont pas touchés).
2. `venv\Scripts\activate`, puis `pip install -r requirements.txt` (nouvelle bibliothèque : **Pillow**, pour vérifier les images de couverture).
3. `python manage.py migrate` (deux migrations : l'image de couverture des formations et le sujet PDF des devoirs).
4. Pour recharger les nouvelles données de démonstration, recréez la base :
```
psql -U postgres -c "DROP DATABASE skillup_app;"
psql -U postgres -c "CREATE DATABASE skillup_app ENCODING 'UTF8' TEMPLATE template0;"
python manage.py migrate
python manage.py charger_demo
```

## Comptes de test (mot de passe de tous : `Test1234!`)
| Email | Rôle |
|---|---|
| admin@skillup.dz | Administrateur (aussi http://127.0.0.1:8000/admin/) |
| samir.haddad@skillup.dz | Formateur (3 formations publiées) |
| leila.mansouri@skillup.dz | Formateur (1 formation en attente de validation, 1 brouillon) |
| yacine.amrani@mail.dz | Apprenant (HTML et CSS à 75 %, JavaScript abandonnée) |
| nadia.boukhalfa@mail.dz | Apprenante diplômée (certificat SKU-2026-HTML-0001) |
| omar.cherif@mail.dz | Compte suspendu (connexion refusée) |
| amina.djebbar@mail.dz | Email non confirmé (connexion refusée) |

## Parcours à essayer
1. **Apprenant** (Yacine) : Mes formations, Continuer, terminer la dernière leçon ; passer le quiz ; rendre le devoir (fichier .zip) ; l'examen final s'ouvre à 100 % ; le certificat arrive quand tout est fait.
2. **Formateur** (Samir) : Corrections, corriger le devoir de Yacine ; Évaluations, créer un quiz et ses questions, le publier ; créer une formation, ajouter un module et une leçon, la soumettre.
3. **Administrateur** (admin) : Validation, ouvrir « Comptabilité générale », la valider ou la refuser avec un motif ; Utilisateurs, suspendre un compte.
4. **Public** : vérifier le code `SKU-2026-HTML-0001` sur « Vérifier un certificat ».

## Tests
```
python manage.py test
```
**166 tests automatiques**, dont un scénario complet entre les trois rôles (création de la formation, validation, inscription, leçons, quiz, devoir, examen, certificat, vérification). PostgreSQL doit être démarré ; Django crée et supprime sa base de test.

## Structure
```
config/        réglages et adresses            comptes/       utilisateur, connexion, rôles, mot de passe oublié
catalogue/     formations, parcours, recherche cours/         modules, leçons, inscriptions, progression
evaluations/   quiz, examen, devoirs, remises   certificats/   certificat PDF et vérification
messagerie/    messages et notifications        formateur/     espace formateur
gestion/       espace administrateur           pages/         contact, à propos, FAQ
tableau_bord/  tableaux de bord                 templates/ static/   pages HTML et charte graphique
```

## Lien avec le script SQL et les diagrammes
Les 18 tables de Django ont les mêmes noms et colonnes que `skillup_postgresql.sql` (comparaison automatique : aucune différence de type ou de nullité). Seules différences : une colonne `last_login` dans `utilisateur` (Django) et un `id` dans `parcours_formation`. Les mots de passe sont hachés par Django.

## Limites connues
- Le minuteur de l'examen et des quiz est côté navigateur (envoi automatique à la fin du temps) ; le serveur ne vérifie pas la durée.
- Les fichiers (couvertures, sujets PDF, devoirs rendus) sont stockés dans le dossier `media/` du projet. Ils ne sont pas servis directement : l'accès passe par des pages protégées (la couverture est publique seulement pour une formation publiée).
- Une formation en validation ou archivée ne peut pas être modifiée (donc sa couverture non plus) ; en brouillon ou publiée, oui.
- Le formulaire de contact envoie un email : il n'est pas enregistré en base.
- Pas encore réalisés : version sombre, version arabe, version mobile dédiée (les pages sont adaptables).
- Pour une mise en ligne : mettre `DEBUG=0`, définir `SECRET_KEY` et `ALLOWED_HOSTS` dans `.env`, configurer un vrai serveur d'emails et un stockage des fichiers.
