-- ============================================================
-- SkillUp - Plateforme de formation professionnelle
-- Script de création de la base de données : PostgreSQL 13+
-- Exécution :
--   createdb -U postgres skillup
--   psql -U postgres -d skillup -f skillup_postgresql.sql
-- ============================================================
DROP VIEW IF EXISTS v_catalogue;
DROP VIEW IF EXISTS v_suivi_apprenants;
DROP VIEW IF EXISTS v_remises_a_corriger;
DROP TABLE IF EXISTS notification CASCADE;
DROP TABLE IF EXISTS message CASCADE;
DROP TABLE IF EXISTS certificat CASCADE;
DROP TABLE IF EXISTS remise CASCADE;
DROP TABLE IF EXISTS devoir CASCADE;
DROP TABLE IF EXISTS resultat_quiz CASCADE;
DROP TABLE IF EXISTS reponse CASCADE;
DROP TABLE IF EXISTS question CASCADE;
DROP TABLE IF EXISTS quiz CASCADE;
DROP TABLE IF EXISTS suivi_lecon CASCADE;
DROP TABLE IF EXISTS inscription CASCADE;
DROP TABLE IF EXISTS lecon CASCADE;
DROP TABLE IF EXISTS module CASCADE;
DROP TABLE IF EXISTS parcours_formation CASCADE;
DROP TABLE IF EXISTS parcours CASCADE;
DROP TABLE IF EXISTS formation CASCADE;
DROP TABLE IF EXISTS categorie CASCADE;
DROP TABLE IF EXISTS utilisateur CASCADE;

-- ============================================================
-- 1. TABLES
-- ============================================================

CREATE TABLE utilisateur (
  id             SERIAL PRIMARY KEY,
  nom            VARCHAR(80)  NOT NULL,
  prenom         VARCHAR(80)  NOT NULL,
  email          VARCHAR(150) NOT NULL UNIQUE,
  mot_de_passe   VARCHAR(255) NOT NULL,              -- mot de passe haché (bcrypt), jamais en clair
  role           VARCHAR(20)  NOT NULL,
  specialite     VARCHAR(100),                       -- renseignée pour les formateurs
  statut         VARCHAR(10)  NOT NULL DEFAULT 'ACTIF',
  email_verifie  BOOLEAN      NOT NULL DEFAULT FALSE,
  date_creation  TIMESTAMP         NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT ck_utilisateur_role   CHECK (role IN ('APPRENANT','FORMATEUR','ADMINISTRATEUR')),
  CONSTRAINT ck_utilisateur_statut CHECK (statut IN ('ACTIF','SUSPENDU'))
);

CREATE TABLE categorie (
  id   SERIAL PRIMARY KEY,
  nom  VARCHAR(80) NOT NULL UNIQUE
);

CREATE TABLE formation (
  id            SERIAL PRIMARY KEY,
  titre         VARCHAR(150) NOT NULL,
  description   TEXT,
  niveau        VARCHAR(15)  NOT NULL DEFAULT 'DEBUTANT',
  duree         INT          NOT NULL,                -- en heures
  statut        VARCHAR(12)  NOT NULL DEFAULT 'BROUILLON',
  motif_refus   TEXT,
  image         VARCHAR(255),                       -- chemin de l'image de couverture (facultatif)
  id_formateur  INT NOT NULL,
  id_categorie  INT NOT NULL,
  CONSTRAINT ck_formation_niveau CHECK (niveau IN ('DEBUTANT','INTERMEDIAIRE','AVANCE')),
  CONSTRAINT ck_formation_statut CHECK (statut IN ('BROUILLON','EN_ATTENTE','PUBLIEE','ARCHIVEE')),
  CONSTRAINT ck_formation_duree  CHECK (duree > 0),
  CONSTRAINT fk_formation_formateur FOREIGN KEY (id_formateur) REFERENCES utilisateur(id),
  CONSTRAINT fk_formation_categorie FOREIGN KEY (id_categorie) REFERENCES categorie(id)
);

CREATE TABLE parcours (
  id           SERIAL PRIMARY KEY,
  titre        VARCHAR(150) NOT NULL,
  description  TEXT
);

CREATE TABLE parcours_formation (
  id_parcours  INT NOT NULL,
  id_formation INT NOT NULL,
  ordre        INT NOT NULL,
  PRIMARY KEY (id_parcours, id_formation),
  CONSTRAINT uq_parcours_ordre UNIQUE (id_parcours, ordre),
  CONSTRAINT fk_pf_parcours  FOREIGN KEY (id_parcours)  REFERENCES parcours(id)  ON DELETE CASCADE,
  CONSTRAINT fk_pf_formation FOREIGN KEY (id_formation) REFERENCES formation(id) ON DELETE CASCADE
);

CREATE TABLE module (
  id            SERIAL PRIMARY KEY,
  titre         VARCHAR(150) NOT NULL,
  ordre         INT NOT NULL,
  id_formation  INT NOT NULL,
  CONSTRAINT uq_module_ordre UNIQUE (id_formation, ordre),
  CONSTRAINT fk_module_formation FOREIGN KEY (id_formation) REFERENCES formation(id) ON DELETE CASCADE
);

CREATE TABLE lecon (
  id             SERIAL PRIMARY KEY,
  titre          VARCHAR(150) NOT NULL,
  type_contenu   VARCHAR(10)  NOT NULL,
  url_contenu    VARCHAR(255),
  description    TEXT,
  duree_estimee  INT,                                 -- en minutes
  ordre          INT NOT NULL,
  id_module      INT NOT NULL,
  CONSTRAINT ck_lecon_type  CHECK (type_contenu IN ('VIDEO','PDF','TEXTE')),
  CONSTRAINT uq_lecon_ordre UNIQUE (id_module, ordre),
  CONSTRAINT fk_lecon_module FOREIGN KEY (id_module) REFERENCES module(id) ON DELETE CASCADE
);

CREATE TABLE inscription (
  id                SERIAL PRIMARY KEY,
  id_apprenant      INT NOT NULL,
  id_formation      INT NOT NULL,
  date_inscription  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  progression       DECIMAL(5,2) NOT NULL DEFAULT 0,
  statut            VARCHAR(12)  NOT NULL DEFAULT 'EN_COURS',
  date_fin          TIMESTAMP,
  CONSTRAINT ck_inscription_statut CHECK (statut IN ('EN_COURS','TERMINEE','ABANDONNEE')),
  CONSTRAINT ck_inscription_progression CHECK (progression BETWEEN 0 AND 100),
  CONSTRAINT uq_inscription UNIQUE (id_apprenant, id_formation),   -- une seule inscription par formation
  CONSTRAINT fk_inscription_apprenant FOREIGN KEY (id_apprenant) REFERENCES utilisateur(id),
  CONSTRAINT fk_inscription_formation FOREIGN KEY (id_formation) REFERENCES formation(id)
);

CREATE TABLE suivi_lecon (
  id              SERIAL PRIMARY KEY,
  id_inscription  INT NOT NULL,
  id_lecon        INT NOT NULL,
  terminee        BOOLEAN NOT NULL DEFAULT FALSE,
  date            TIMESTAMP,
  CONSTRAINT uq_suivi UNIQUE (id_inscription, id_lecon),
  CONSTRAINT fk_suivi_inscription FOREIGN KEY (id_inscription) REFERENCES inscription(id) ON DELETE CASCADE,
  CONSTRAINT fk_suivi_lecon       FOREIGN KEY (id_lecon)       REFERENCES lecon(id)       ON DELETE CASCADE
);

CREATE TABLE quiz (
  id             SERIAL PRIMARY KEY,
  titre          VARCHAR(150) NOT NULL,
  type_quiz      VARCHAR(12)  NOT NULL DEFAULT 'MODULE',
  duree          INT,                                  -- en minutes
  note_minimale  DECIMAL(4,2) NOT NULL DEFAULT 10,
  statut         VARCHAR(10)  NOT NULL DEFAULT 'BROUILLON',
  id_formation   INT NOT NULL,
  id_module      INT,                                  -- NULL pour l'examen final
  CONSTRAINT ck_quiz_type   CHECK (type_quiz IN ('MODULE','EXAMEN_FINAL')),
  CONSTRAINT ck_quiz_statut CHECK (statut IN ('BROUILLON','PUBLIE')),
  CONSTRAINT ck_quiz_note   CHECK (note_minimale BETWEEN 0 AND 20),
  CONSTRAINT ck_quiz_module CHECK ((type_quiz = 'MODULE' AND id_module IS NOT NULL)
                                OR (type_quiz = 'EXAMEN_FINAL' AND id_module IS NULL)),
  CONSTRAINT fk_quiz_formation FOREIGN KEY (id_formation) REFERENCES formation(id) ON DELETE CASCADE,
  CONSTRAINT fk_quiz_module    FOREIGN KEY (id_module)    REFERENCES module(id)    ON DELETE CASCADE
);
-- au plus un examen final par formation
CREATE UNIQUE INDEX uq_quiz_examen ON quiz (id_formation) WHERE type_quiz = 'EXAMEN_FINAL';

CREATE TABLE question (
  id        SERIAL PRIMARY KEY,
  enonce    TEXT NOT NULL,
  id_quiz   INT NOT NULL,
  CONSTRAINT fk_question_quiz FOREIGN KEY (id_quiz) REFERENCES quiz(id) ON DELETE CASCADE
);

CREATE TABLE reponse (
  id           SERIAL PRIMARY KEY,
  texte        TEXT NOT NULL,
  est_correcte BOOLEAN NOT NULL DEFAULT FALSE,
  id_question  INT NOT NULL,
  CONSTRAINT fk_reponse_question FOREIGN KEY (id_question) REFERENCES question(id) ON DELETE CASCADE
);

CREATE TABLE resultat_quiz (
  id            SERIAL PRIMARY KEY,
  id_apprenant  INT NOT NULL,
  id_quiz       INT NOT NULL,
  note          DECIMAL(4,2) NOT NULL,
  reussi        BOOLEAN NOT NULL,
  date          TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT ck_resultat_note CHECK (note BETWEEN 0 AND 20),
  CONSTRAINT fk_resultat_apprenant FOREIGN KEY (id_apprenant) REFERENCES utilisateur(id),
  CONSTRAINT fk_resultat_quiz      FOREIGN KEY (id_quiz)      REFERENCES quiz(id) ON DELETE CASCADE
);

CREATE TABLE devoir (
  id              SERIAL PRIMARY KEY,
  titre           VARCHAR(150) NOT NULL,
  consigne        TEXT,
  date_limite     TIMESTAMP,
  bareme          DECIMAL(4,2) NOT NULL DEFAULT 20,
  format_accepte  VARCHAR(5)   NOT NULL DEFAULT 'PDF',
  fichier_sujet   VARCHAR(255),                       -- chemin du sujet en PDF (facultatif)
  statut          VARCHAR(10)  NOT NULL DEFAULT 'BROUILLON',
  id_module       INT NOT NULL,
  CONSTRAINT ck_devoir_format CHECK (format_accepte IN ('PDF','DOCX','ZIP')),
  CONSTRAINT ck_devoir_statut CHECK (statut IN ('BROUILLON','PUBLIE')),
  CONSTRAINT fk_devoir_module FOREIGN KEY (id_module) REFERENCES module(id) ON DELETE CASCADE
);

CREATE TABLE remise (
  id            SERIAL PRIMARY KEY,
  id_devoir     INT NOT NULL,
  id_apprenant  INT NOT NULL,
  fichier       VARCHAR(255) NOT NULL,
  date_remise   TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  note          DECIMAL(4,2),                         -- NULL tant que le devoir n'est pas corrigé
  commentaire   TEXT,
  CONSTRAINT ck_remise_note CHECK (note IS NULL OR note BETWEEN 0 AND 20),
  CONSTRAINT uq_remise UNIQUE (id_devoir, id_apprenant),
  CONSTRAINT fk_remise_devoir    FOREIGN KEY (id_devoir)    REFERENCES devoir(id) ON DELETE CASCADE,
  CONSTRAINT fk_remise_apprenant FOREIGN KEY (id_apprenant) REFERENCES utilisateur(id)
);

CREATE TABLE certificat (
  id                 SERIAL PRIMARY KEY,
  id_inscription     INT NOT NULL UNIQUE,              -- un seul certificat par inscription
  date_emission      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  code_verification  VARCHAR(40) NOT NULL UNIQUE,
  CONSTRAINT fk_certificat_inscription FOREIGN KEY (id_inscription) REFERENCES inscription(id)
);

CREATE TABLE message (
  id               SERIAL PRIMARY KEY,
  id_expediteur    INT NOT NULL,
  id_destinataire  INT NOT NULL,
  sujet            VARCHAR(150),
  contenu          TEXT NOT NULL,
  date             TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  lu               BOOLEAN NOT NULL DEFAULT FALSE,
  CONSTRAINT ck_message_distincts CHECK (id_expediteur <> id_destinataire),
  CONSTRAINT fk_message_expediteur   FOREIGN KEY (id_expediteur)   REFERENCES utilisateur(id),
  CONSTRAINT fk_message_destinataire FOREIGN KEY (id_destinataire) REFERENCES utilisateur(id)
);

CREATE TABLE notification (
  id              SERIAL PRIMARY KEY,
  id_utilisateur  INT NOT NULL,
  type            VARCHAR(25) NOT NULL,
  contenu         VARCHAR(255) NOT NULL,
  date            TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  lue             BOOLEAN NOT NULL DEFAULT FALSE,
  CONSTRAINT ck_notification_type CHECK (type IN ('NOUVEAU_MESSAGE','DEVOIR_RENDU','DEVOIR_NOTE',
      'FORMATION_VALIDEE','FORMATION_REFUSEE','FORMATION_A_VALIDER','CERTIFICAT_DISPONIBLE')),
  CONSTRAINT fk_notification_utilisateur FOREIGN KEY (id_utilisateur) REFERENCES utilisateur(id) ON DELETE CASCADE
);

-- ============================================================
-- 2. INDEX UTILES (en plus des clés primaires et uniques)
-- ============================================================
CREATE INDEX idx_formation_statut     ON formation (statut);
CREATE INDEX idx_inscription_statut   ON inscription (statut);
CREATE INDEX idx_message_destinataire ON message (id_destinataire, lu);
CREATE INDEX idx_notification_user    ON notification (id_utilisateur, lue);
CREATE INDEX idx_resultat_apprenant   ON resultat_quiz (id_apprenant, id_quiz);

-- ============================================================
-- 3. DONNÉES DE TEST
--    Mot de passe de TOUS les comptes de test : Test1234!
-- ============================================================

INSERT INTO utilisateur (id, nom, prenom, email, mot_de_passe, role, specialite, statut, email_verifie, date_creation) VALUES
(1, 'Benali',    'Karim',  'admin@skillup.dz',              '$2b$10$AcbgqyrDM.Y/2ok/fzCmGum3Z4j3EJoA8PSQIP0KPcVSAmM15BAnq', 'ADMINISTRATEUR', NULL,                      'ACTIF',    TRUE,  '2026-09-01 09:00:00'),
(2, 'Haddad',    'Samir',  'samir.haddad@skillup.dz',       '$2b$10$AcbgqyrDM.Y/2ok/fzCmGum3Z4j3EJoA8PSQIP0KPcVSAmM15BAnq', 'FORMATEUR',      'Développement web',       'ACTIF',    TRUE,  '2026-09-02 10:00:00'),
(3, 'Mansouri',  'Leila',  'leila.mansouri@skillup.dz',     '$2b$10$AcbgqyrDM.Y/2ok/fzCmGum3Z4j3EJoA8PSQIP0KPcVSAmM15BAnq', 'FORMATEUR',      'Comptabilité et gestion', 'ACTIF',    TRUE,  '2026-09-02 10:30:00'),
(4, 'Amrani',    'Yacine', 'yacine.amrani@mail.dz',         '$2b$10$AcbgqyrDM.Y/2ok/fzCmGum3Z4j3EJoA8PSQIP0KPcVSAmM15BAnq', 'APPRENANT',      NULL,                      'ACTIF',    TRUE,  '2026-09-10 14:00:00'),
(5, 'Boukhalfa', 'Nadia',  'nadia.boukhalfa@mail.dz',       '$2b$10$AcbgqyrDM.Y/2ok/fzCmGum3Z4j3EJoA8PSQIP0KPcVSAmM15BAnq', 'APPRENANT',      NULL,                      'ACTIF',    TRUE,  '2026-09-10 15:00:00'),
(6, 'Cherif',    'Omar',   'omar.cherif@mail.dz',           '$2b$10$AcbgqyrDM.Y/2ok/fzCmGum3Z4j3EJoA8PSQIP0KPcVSAmM15BAnq', 'APPRENANT',      NULL,                      'SUSPENDU', TRUE,  '2026-09-12 11:00:00'),
(7, 'Djebbar',   'Amina',  'amina.djebbar@mail.dz',         '$2b$10$AcbgqyrDM.Y/2ok/fzCmGum3Z4j3EJoA8PSQIP0KPcVSAmM15BAnq', 'APPRENANT',      NULL,                      'ACTIF',    FALSE, '2026-10-30 08:00:00');

INSERT INTO categorie (id, nom) VALUES
(1, 'Développement'), (2, 'Comptabilité'), (3, 'Marketing'), (4, 'Électricité');

INSERT INTO formation (id, titre, description, niveau, duree, statut, motif_refus, id_formateur, id_categorie) VALUES
(1, 'HTML et CSS',            'Créer et mettre en forme des pages web.',        'DEBUTANT',      20, 'PUBLIEE',    NULL, 2, 1),
(2, 'JavaScript',             'Programmer le comportement des pages web.',      'INTERMEDIAIRE', 30, 'PUBLIEE',    NULL, 2, 1),
(3, 'Base de données',        'Concevoir et interroger une base de données.',   'INTERMEDIAIRE', 25, 'PUBLIEE',    NULL, 2, 1),
(4, 'Comptabilité générale',  'Les bases de la comptabilité d''entreprise.',    'DEBUTANT',      40, 'EN_ATTENTE', NULL, 3, 2),
(5, 'Marketing digital',      'Réseaux sociaux et publicité en ligne.',         'DEBUTANT',      35, 'BROUILLON',  NULL, 3, 3);

INSERT INTO parcours (id, titre, description) VALUES
(1, 'Développeur web', 'Parcours complet pour devenir développeur web.');
INSERT INTO parcours_formation (id_parcours, id_formation, ordre) VALUES (1, 1, 1), (1, 2, 2), (1, 3, 3);

INSERT INTO module (id, titre, ordre, id_formation) VALUES
(1, 'Introduction au HTML',      1, 1),
(2, 'Mise en forme avec CSS',    2, 1),
(3, 'Bases du langage',          1, 2);

INSERT INTO lecon (id, titre, type_contenu, url_contenu, description, duree_estimee, ordre, id_module) VALUES
(1, 'Structure d''une page',     'VIDEO', 'https://exemple.dz/videos/structure.mp4', 'Les balises html, head et body.', 12, 1, 1),
(2, 'Balises essentielles',      'PDF',   'https://exemple.dz/pdf/balises.pdf',      'Titres, paragraphes, liens.',     20, 2, 1),
(3, 'Les sélecteurs CSS',        'VIDEO', 'https://exemple.dz/videos/selecteurs.mp4','Cibler les éléments.',            15, 1, 2),
(4, 'Mise en page avec flexbox', 'TEXTE', NULL,                                       'Aligner et répartir les blocs.',  25, 2, 2),
(5, 'Variables et types',        'VIDEO', 'https://exemple.dz/videos/variables.mp4', 'Déclarer des variables.',          18, 1, 3),
(6, 'Les fonctions',             'PDF',   'https://exemple.dz/pdf/fonctions.pdf',    'Écrire et appeler une fonction.', 22, 2, 3);

INSERT INTO quiz (id, titre, type_quiz, duree, note_minimale, statut, id_formation, id_module) VALUES
(1, 'Quiz : Introduction au HTML',    'MODULE',       15, 10, 'PUBLIE',    1, 1),
(2, 'Examen final : HTML et CSS',     'EXAMEN_FINAL', 45, 12, 'PUBLIE',    1, NULL),
(3, 'Quiz : Bases du langage',        'MODULE',       15, 10, 'BROUILLON', 2, 3);

INSERT INTO question (id, enonce, id_quiz) VALUES
(1, 'Quelle balise définit un paragraphe ?',            1),
(2, 'Quelle balise crée un lien hypertexte ?',          1),
(3, 'Quelle propriété CSS change la couleur du texte ?',2);

INSERT INTO reponse (id, texte, est_correcte, id_question) VALUES
(1, '<p>',        TRUE,  1), (2, '<div>',      FALSE, 1), (3, '<span>',    FALSE, 1),
(4, '<a>',        TRUE,  2), (5, '<link>',     FALSE, 2), (6, '<href>',    FALSE, 2),
(7, 'color',      TRUE,  3), (8, 'font-color', FALSE, 3), (9, 'text-style',FALSE, 3);

INSERT INTO devoir (id, titre, consigne, date_limite, bareme, format_accepte, statut, id_module) VALUES
(1, 'Créer une page de présentation', 'Réalisez une page HTML/CSS qui vous présente.', '2026-12-15 23:59:00', 20, 'ZIP', 'PUBLIE', 2);

INSERT INTO inscription (id, id_apprenant, id_formation, date_inscription, progression, statut, date_fin) VALUES
(1, 4, 1, '2026-10-05 10:00:00',  75, 'EN_COURS',   NULL),
(2, 5, 1, '2026-09-15 10:00:00', 100, 'TERMINEE',   '2026-10-20 16:00:00'),
(3, 4, 2, '2026-10-10 11:00:00',  50, 'ABANDONNEE', NULL),
(4, 5, 2, '2026-10-12 09:30:00',   0, 'EN_COURS',   NULL);

INSERT INTO suivi_lecon (id_inscription, id_lecon, terminee, date) VALUES
(1, 1, TRUE,  '2026-10-05 10:30:00'), (1, 2, TRUE,  '2026-10-06 18:00:00'),
(1, 3, TRUE,  '2026-10-08 19:00:00'), (1, 4, FALSE, NULL),
(3, 5, TRUE,  '2026-10-11 20:00:00'),
(2, 1, TRUE,  '2026-09-16 10:00:00'), (2, 2, TRUE,  '2026-09-18 10:00:00'),
(2, 3, TRUE,  '2026-09-25 10:00:00'), (2, 4, TRUE,  '2026-10-02 10:00:00');

INSERT INTO resultat_quiz (id_apprenant, id_quiz, note, reussi, date) VALUES
(4, 1, 14.00, TRUE, '2026-10-07 20:00:00'),
(5, 1, 16.50, TRUE, '2026-09-20 11:00:00'),
(5, 2, 15.00, TRUE, '2026-10-19 15:00:00');

INSERT INTO remise (id_devoir, id_apprenant, fichier, date_remise, note, commentaire) VALUES
(1, 5, 'uploads/remise_nadia.zip',  '2026-10-02 12:00:00', 17.00, 'Très bon travail, mise en page soignée.'),
(1, 4, 'uploads/remise_yacine.zip', '2026-10-30 21:00:00', NULL,  NULL);

INSERT INTO certificat (id_inscription, date_emission, code_verification) VALUES
(2, '2026-10-20 16:00:00', 'SKU-2026-HTML-0001');

INSERT INTO message (id_expediteur, id_destinataire, sujet, contenu, date, lu) VALUES
(4, 2, 'Question sur le module 2', 'Bonjour, pouvez-vous réexpliquer les sélecteurs CSS ?', '2026-10-09 18:00:00', TRUE),
(2, 4, 'Re: Question sur le module 2', 'Bien sûr, regardez la leçon 3 puis refaites l''exercice.', '2026-10-09 20:00:00', FALSE),
(3, 1, 'Validation de formation', 'Ma formation de comptabilité est prête pour la validation.', '2026-11-02 09:00:00', FALSE);

INSERT INTO notification (id_utilisateur, type, contenu, date, lue) VALUES
(2, 'DEVOIR_RENDU',          'Yacine Amrani a rendu le devoir 1',                '2026-10-30 21:00:00', FALSE),
(4, 'NOUVEAU_MESSAGE',       'Nouveau message de Samir Haddad',                  '2026-10-09 20:00:00', FALSE),
(5, 'DEVOIR_NOTE',           'Votre devoir 1 a été noté',                        '2026-10-03 09:00:00', TRUE),
(5, 'CERTIFICAT_DISPONIBLE', 'Votre certificat HTML et CSS est disponible',      '2026-10-20 16:00:00', TRUE),
(1, 'FORMATION_A_VALIDER',   'Comptabilité générale attend votre validation',    '2026-11-02 09:00:00', FALSE);

-- ============================================================
-- 4. VUES UTILES
-- ============================================================

-- Catalogue public : formations publiées avec formateur et catégorie
CREATE VIEW v_catalogue AS
SELECT f.id, f.titre, f.niveau, f.duree, c.nom AS categorie,
       CONCAT(u.prenom, ' ', u.nom) AS formateur
FROM formation f
JOIN categorie c   ON c.id = f.id_categorie
JOIN utilisateur u ON u.id = f.id_formateur
WHERE f.statut = 'PUBLIEE';

-- Suivi des apprenants (page « Suivi » du formateur)
CREATE VIEW v_suivi_apprenants AS
SELECT i.id AS id_inscription, f.id AS id_formation, f.titre AS formation,
       CONCAT(a.prenom, ' ', a.nom) AS apprenant, i.progression, i.statut,
       (SELECT AVG(r.note) FROM resultat_quiz r
         JOIN quiz q ON q.id = r.id_quiz
        WHERE r.id_apprenant = i.id_apprenant AND q.id_formation = i.id_formation) AS moyenne_quiz
FROM inscription i
JOIN formation f   ON f.id = i.id_formation
JOIN utilisateur a ON a.id = i.id_apprenant;

-- Devoirs à corriger (page « Corrections » du formateur)
CREATE VIEW v_remises_a_corriger AS
SELECT r.id AS id_remise, d.titre AS devoir, CONCAT(a.prenom, ' ', a.nom) AS apprenant, r.date_remise
FROM remise r
JOIN devoir d      ON d.id = r.id_devoir
JOIN utilisateur a ON a.id = r.id_apprenant
WHERE r.note IS NULL;

-- Remise à niveau des séquences après l'insertion des identifiants de test
SELECT setval(pg_get_serial_sequence('utilisateur', 'id'), (SELECT MAX(id) FROM utilisateur));
SELECT setval(pg_get_serial_sequence('categorie', 'id'), (SELECT MAX(id) FROM categorie));
SELECT setval(pg_get_serial_sequence('formation', 'id'), (SELECT MAX(id) FROM formation));
SELECT setval(pg_get_serial_sequence('parcours', 'id'), (SELECT MAX(id) FROM parcours));
SELECT setval(pg_get_serial_sequence('module', 'id'), (SELECT MAX(id) FROM module));
SELECT setval(pg_get_serial_sequence('lecon', 'id'), (SELECT MAX(id) FROM lecon));
SELECT setval(pg_get_serial_sequence('inscription', 'id'), (SELECT MAX(id) FROM inscription));
SELECT setval(pg_get_serial_sequence('suivi_lecon', 'id'), (SELECT MAX(id) FROM suivi_lecon));
SELECT setval(pg_get_serial_sequence('quiz', 'id'), (SELECT MAX(id) FROM quiz));
SELECT setval(pg_get_serial_sequence('question', 'id'), (SELECT MAX(id) FROM question));
SELECT setval(pg_get_serial_sequence('reponse', 'id'), (SELECT MAX(id) FROM reponse));
SELECT setval(pg_get_serial_sequence('resultat_quiz', 'id'), (SELECT MAX(id) FROM resultat_quiz));
SELECT setval(pg_get_serial_sequence('devoir', 'id'), (SELECT MAX(id) FROM devoir));
SELECT setval(pg_get_serial_sequence('remise', 'id'), (SELECT MAX(id) FROM remise));
SELECT setval(pg_get_serial_sequence('certificat', 'id'), (SELECT MAX(id) FROM certificat));
SELECT setval(pg_get_serial_sequence('message', 'id'), (SELECT MAX(id) FROM message));
SELECT setval(pg_get_serial_sequence('notification', 'id'), (SELECT MAX(id) FROM notification));

-- ============================================================
-- 5. REQUÊTES D'EXEMPLE (utilisées par l'application)
-- ============================================================
-- Connexion : retrouver un compte par email
--   SELECT id, mot_de_passe, role, statut, email_verifie FROM utilisateur WHERE email = 'nadia.boukhalfa@mail.dz';
-- Catalogue avec recherche par mot-clé et catégorie
--   SELECT * FROM v_catalogue WHERE titre LIKE '%CSS%' AND categorie = 'Développement';
-- Mes formations (apprenant 4) avec progression
--   SELECT f.titre, i.progression, i.statut FROM inscription i JOIN formation f ON f.id = i.id_formation WHERE i.id_apprenant = 4;
-- Progression d'une inscription = leçons terminées / leçons de la formation
--   SELECT 100.0 * SUM(CASE WHEN s.terminee THEN 1 ELSE 0 END) / COUNT(l.id) AS progression
--   FROM lecon l JOIN module m ON m.id = l.id_module
--   LEFT JOIN suivi_lecon s ON s.id_lecon = l.id AND s.id_inscription = 1
--   WHERE m.id_formation = 1;
-- Vérification d'un certificat par son code (page publique)
--   SELECT a.prenom, a.nom, f.titre, c.date_emission
--   FROM certificat c JOIN inscription i ON i.id = c.id_inscription
--   JOIN utilisateur a ON a.id = i.id_apprenant JOIN formation f ON f.id = i.id_formation
--   WHERE c.code_verification = 'SKU-2026-HTML-0001';
-- Notifications non lues d'un utilisateur (compteur de la cloche)
--   SELECT COUNT(*) FROM notification WHERE id_utilisateur = 4 AND lue = FALSE;
-- Conversation entre deux utilisateurs
--   SELECT * FROM message WHERE (id_expediteur = 4 AND id_destinataire = 2) OR (id_expediteur = 2 AND id_destinataire = 4) ORDER BY date;
