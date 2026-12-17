# API EduSmart — référence pour le frontend

Ce document décrit chaque route de l'API : méthode, rôle requis, requête et
réponse. Les exemples sont des réponses réelles de l'API, raccourcies là où
c'est indiqué par `…`. La documentation interactive reste disponible sur
http://127.0.0.1:8001/docs une fois l'API lancée (voir le README, section Backend).

## Conventions

- **Adresse** : toutes les routes commencent par `/api`. En développement, le
  serveur Vite proxifie `/api` vers l'API : le frontend appelle `/api/...`
  sans écrire d'hôte (`VITE_API_BASE_URL` vide).
- **Corps** : JSON (`Content-Type: application/json`), sauf la connexion, qui
  est un formulaire (`application/x-www-form-urlencoded`).
- **Authentification** : `Authorization: Bearer <access_token>`. Le jeton
  s'obtient par `POST /api/auth/login` et dure `expires_in` secondes (une heure
  par défaut). Il n'y a pas de jeton de rafraîchissement : à l'expiration (401),
  renvoyer l'utilisateur vers la connexion.
- **Rôles** : `etudiant` ou `administrateur`. Dans ce document, « connecté »
  signifie : étudiant ou administrateur, avec un compte actif.
- **Dates** : ISO 8601 en UTC, par exemple `"2026-12-03T20:38:37.573869Z"`.
- **Pagination** : paramètres `page` (à partir de 1) et `taille` (1 à 100,
  20 par défaut). Réponse : `{"elements": [...], "total", "page", "taille", "pages"}`.

### Erreurs

| Code | Quand | Corps |
| --- | --- | --- |
| 401 | Jeton absent, invalide, expiré, compte supprimé, ou mot de passe réinitialisé depuis la connexion | `{"detail": "Authentification requise : jeton absent, invalide ou expiré."}` |
| 403 | Compte désactivé, ou étudiant sur une route administrateur | `{"detail": "Ce compte est désactivé. Contacter un administrateur."}` ou `{"detail": "Accès réservé aux administrateurs."}` |
| 404 | Ressource inconnue, ou prédiction d'un autre compte | `{"detail": "Prédiction introuvable."}` |
| 409 | Email déjà utilisé, dernier administrateur protégé, recommandations d'une prédiction faite avec un autre modèle, recalcul d'import impossible | `{"detail": "Un compte existe déjà avec cet email."}` |
| 422 | Données refusées : un élément par champ | voir ci-dessous |
| 503 | Modèle ou jeu préparé absent côté serveur | `{"detail": "Aucun modèle entraîné : le dossier … est vide ou absent. Lancer : …"}` |

Une erreur 422 contient la liste des champs refusés. `loc[1]` est le nom du
champ : il sert à placer le message sous le bon champ du formulaire. La valeur
envoyée n'est jamais renvoyée.

```json
{
  "detail": [
    {"loc": ["body", "presence"], "msg": "150 hors des bornes [0 ; 100]", "type": "saisie_invalide"},
    {"loc": ["body", "sommeil"], "msg": "valeur numérique attendue, reçu str", "type": "saisie_invalide"}
  ]
}
```

## Résumé des routes

| Méthode et route | Rôle requis |
| --- | --- |
| `GET /api/health` | aucun |
| `POST /api/auth/register` | aucun |
| `POST /api/auth/login` | aucun |
| `GET /api/auth/me` | connecté |
| `POST /api/auth/password-reset/request` | aucun |
| `POST /api/auth/password-reset/confirm` | aucun (jeton du lien) |
| `GET /api/users/me` | connecté |
| `PATCH /api/users/me` | connecté |
| `POST /api/users/me/password` | connecté |
| `DELETE /api/users/me` | connecté |
| `GET /api/predictions/schema` | connecté |
| `POST /api/predictions` | connecté |
| `GET /api/predictions/me` | connecté |
| `GET /api/predictions/{id}` | connecté, propriétaire de la prédiction |
| `DELETE /api/predictions/{id}` | connecté, propriétaire de la prédiction |
| `GET /api/predictions/{id}/recommendations` | connecté, propriétaire de la prédiction |
| `POST /api/recommendations/simulation` | connecté |
| `GET /api/dashboard/indicators` | administrateur |
| `GET /api/dashboard/shap-global` | administrateur |
| `GET /api/dashboard/me` | connecté |
| `POST /api/assistant/questions` | connecté |
| `GET /api/admin/users` | administrateur |
| `GET /api/admin/users/{id}` | administrateur |
| `PATCH /api/admin/users/{id}` | administrateur |
| `DELETE /api/admin/users/{id}` | administrateur |
| `POST /api/admin/users/{id}/password-reset` | administrateur |
| `GET /api/admin/predictions` | administrateur |
| `POST /api/admin/dataset` | administrateur |
| `GET /api/admin/dataset` | administrateur |
| `GET /api/admin/dataset/{id}` | administrateur |
| `POST /api/admin/dataset/{id}/recalcul` | administrateur |
| `DELETE /api/admin/dataset/actif` | administrateur |
| `GET /api/admin/profils-faibles` | administrateur |
| `GET /api/admin/statistiques` | administrateur |
| `GET /api/admin/modele` | administrateur |

---

## Santé

### `GET /api/health` — aucun rôle

État de l'API, de PostgreSQL et du modèle. Si `modele` vaut `"down"`, les
routes de prédiction et de tableau de bord répondent 503.

```json
{"status": "ok", "service": "pfa-student-productivity-api", "database": "up", "modele": "up"}
```

## Authentification

### `POST /api/auth/register` — aucun rôle

Crée toujours un compte **étudiant**. Mot de passe : au moins 8 caractères.

Requête :

```json
{"email": "etudiant@exemple.fr", "mot_de_passe": "motdepasse-1", "nom_complet": "Étudiant Exemple"}
```

Réponse 201 :

```json
{
  "id": 2,
  "email": "etudiant@exemple.fr",
  "nom_complet": "Étudiant Exemple",
  "role": "etudiant",
  "actif": true,
  "cree_le": "2026-12-03T20:38:37.234063Z",
  "mis_a_jour_le": "2026-12-03T20:38:37.234081Z"
}
```

Erreurs : 409 si l'email existe déjà, 422 si un champ est refusé.

### `POST /api/auth/login` — aucun rôle

Formulaire OAuth2 : le champ s'appelle `username` mais contient l'email.

```js
const corps = new URLSearchParams({ username: email, password: motDePasse });
const reponse = await fetch("/api/auth/login", { method: "POST", body: corps });
```

Réponse 200 :

```json
{"access_token": "eyJhbGciOiJIUzI1NiIs…", "token_type": "bearer", "expires_in": 3600}
```

Erreurs : 401 `{"detail": "Email ou mot de passe incorrect."}` ; 403 si le compte est désactivé.

### `GET /api/auth/me` — connecté

Compte connecté, même forme que la réponse de `register`. Sert à connaître
le rôle après la connexion, pour afficher ou non les écrans administrateur.

### Mot de passe oublié

Aucun service d'email. Avec `ENVIRONMENT=development`, le lien est écrit dans les
journaux de l'API (niveau WARNING, logger `pfa.reinitialisation`) ; dans tout autre
environnement, il n'est écrit nulle part. Le lien a la forme
`{FRONTEND_URL}/reinitialiser-mot-de-passe?jeton=<jeton>` : la page du frontend lit
`jeton` dans l'adresse et appelle `confirm`.

Le jeton : 256 bits aléatoires, stocké haché (SHA-256), valable 30 minutes
(`PASSWORD_RESET_EXPIRE_MINUTES`), à usage unique. Une nouvelle demande invalide le
lien précédent. Après la confirmation, toutes les sessions ouvertes du compte
reçoivent 401 (le jeton de connexion porte la version du mot de passe, `mdp`).

#### `POST /api/auth/password-reset/request` — aucun rôle

Requête : `{"email": "alice@exemple.fr"}`. Réponse **202**, identique que le compte
existe ou non (aucune information divulguée) :

```json
{"message": "Si un compte actif correspond à cet email, un lien de réinitialisation vient d'être envoyé. Il est valable 30 minutes et ne sert qu'une fois."}
```

#### `POST /api/auth/password-reset/confirm` — aucun rôle

Requête : `{"jeton": "<jeton du lien>", "nouveau_mot_de_passe": "…"}`.
Réponse 200 `{"message": "Mot de passe modifié. Vous pouvez vous connecter avec le nouveau mot de passe."}`.
Erreurs : 400 `{"detail": "Lien de réinitialisation invalide, expiré ou déjà utilisé. Faire une nouvelle demande."}` ;
422 si le nouveau mot de passe est trop court (le jeton n'est alors pas consommé).

## Profil

### `GET /api/users/me` — connecté

Même réponse que `GET /api/auth/me`.

### `PATCH /api/users/me` — connecté

Requête : `{"nom_complet": "Nouveau Nom"}` (aucun autre champ accepté, 422 sinon).
Réponse 200 : le compte mis à jour.

### `POST /api/users/me/password` — connecté

Requête : `{"ancien_mot_de_passe": "…", "nouveau_mot_de_passe": "…"}`.
Réponse 204 sans corps. 400 `{"detail": "L'ancien mot de passe est incorrect."}`.

### `DELETE /api/users/me` — connecté

Supprime le compte et toutes ses prédictions. Réponse 204. 409 si c'est le
dernier administrateur actif.

## Prédictions

### `GET /api/predictions/schema` — connecté

Champs du formulaire, dans l'ordre d'affichage. Construire le formulaire à partir de cette
réponse : les champs dépendent du modèle entraîné.

- `source: "modele"` : entre dans le calcul du score ;
- `source: "declare"` (sommeil, stress, concentration, devoirs) : sert seulement aux conseils ;
- `options` non vide : liste de choix ; `pas` vaut 1 pour un nombre entier ;
- `erreur_moyenne` : erreur absolue moyenne du modèle, en points.

Deux champs sur 11 :

```json
{
  "champs": [
    {
      "nom": "presence",
      "libelle": "Présence en cours",
      "unite": "%",
      "type": "number",
      "source": "modele",
      "pas": 0.5,
      "minimum": 0.0,
      "maximum": 100.0,
      "minimum_observe": 0.0,
      "maximum_observe": 100.0,
      "valeur_par_defaut": 91.5,
      "aide": "Part des cours suivis ce semestre.",
      "options": []
    },
    {
      "nom": "stress",
      "libelle": "Niveau de stress",
      "unite": "/10",
      "type": "number",
      "source": "declare",
      "pas": 1.0,
      "minimum": 1.0,
      "maximum": 10.0,
      "minimum_observe": null,
      "maximum_observe": null,
      "valeur_par_defaut": 5.0,
      "aide": "1 : très calme ; 10 : extrêmement stressé.",
      "options": []
    }
  ],
  "score": {
    "minimum": 0.0,
    "maximum": 100.0,
    "decimales": 2
  },
  "niveaux": {
    "faible_si_inferieur_a": 70.0,
    "eleve_a_partir_de": 90.0
  },
  "erreur_moyenne": 4.2,
  "avertissement": "Ce score estime votre moyenne générale, ramenée sur 100. Le modèle a appris sur une enquête réelle menée dans une université du Bangladesh : il peut se tromper, surtout dans un autre système de notes. Ce n'est ni une note officielle, ni un diagnostic.",
  "version_modele": "9f2e13aaaf40958dd0e894067fe99e0cf01d9839fc8ac5ebc47d4cb1d65f16a6"
}
```

### `POST /api/predictions` — connecté

Corps : tous les champs du schéma.

```json
{
  "heures_etude": 2,
  "heures_reseaux": 4,
  "presence": 80,
  "devoirs_a_temps": 85,
  "sommeil": 6,
  "stress": 7,
  "concentration": 60,
  "sgpa_precedent": 2.8,
  "semestre": 5,
  "credits": 60
}
```

Réponse 201 (contributions et recommandations abrégées). `valeur_de_base` + somme des
contributions = `score_brut`, à un centième près.

```json
{
  "id": 5,
  "cree_le": "2026-12-16T15:30:38.104776Z",
  "saisie": {
    "heures_etude": 2.0,
    "heures_reseaux": 4.0,
    "presence": 80.0,
    "devoirs_a_temps": 85.0,
    "sommeil": 6.0,
    "stress": 7.0,
    "concentration": 60.0,
    "sgpa_precedent": 2.8,
    "semestre": 5.0,
    "credits": 60.0
  },
  "score": 77.32,
  "score_borne": false,
  "niveau": {
    "code": "moyen",
    "libelle": "Moyen",
    "seuils": {
      "faible_si_inferieur_a": 70.0,
      "eleve_a_partir_de": 90.0
    }
  },
  "version_modele": "9f2e13aaaf40958dd0e894067fe99e0cf01d9839fc8ac5ebc47d4cb1d65f16a6",
  "score_brut": 77.3182517687755,
  "explication": {
    "valeur_de_base": 82.43312643922826,
    "somme_contributions": -5.1148746704527515,
    "unite": "points de score de productivité",
    "contributions": [
      {
        "variable": "presence",
        "libelle": "Présence en cours",
        "unite": "%",
        "valeur_saisie": 80.0,
        "moyenne_reference": 88.00123762376238,
        "contribution": -4.492552153052301,
        "sens": "diminue",
        "explication": "Présence en cours : 80 % (moyenne de l'enquête : 88 %) ; fait baisser le score de 4,49 points."
      },
      {
        "variable": "credits",
        "libelle": "Crédits validés",
        "unite": "",
        "valeur_saisie": 60.0,
        "moyenne_reference": 77.32673267326733,
        "contribution": -1.8232465530838835,
        "sens": "diminue",
        "explication": "Crédits validés : 60 (moyenne de l'enquête : 77,33) ; fait baisser le score de 1,82 point."
      }
    ],
    "bornage": {
      "applique": false,
      "message": null
    },
    "avertissement": "Ces contributions décrivent le calcul du modèle, appris sur une enquête auprès d'étudiants. Elles ne prouvent pas qu'une habitude cause un meilleur ou un moins bon résultat. Pour les heures d'étude et les réseaux sociaux, dont l'effet est très faible, le sens est fixé à l'entraînement."
  },
  "recommandations": {
    "recommandations": [
      {
        "regle": "STRESS_APAISE",
        "variable": "stress",
        "libelle": "Niveau de stress",
        "unite": "/10",
        "origine": "declare",
        "valeur_actuelle": 7.0,
        "valeur_cible": 5.0,
        "ecart": -2.0,
        "contribution_shap_actuelle": null,
        "raison": "habitude déclarée, hors du calcul du score",
        "priorite": "haute",
        "titre": "Faire baisser la pression",
        "conseil": "Planifiez la semaine, découpez les gros travaux, gardez des pauses et une activité qui vous fait du bien. Votre stress est élevé : en parler au service d'accompagnement de votre école peut vraiment aider, vous n'avez pas à gérer cela seul.",
        "mention": "Conseil de bonne pratique, sans garantie d'effet sur votre score."
      }
    ],
    "message": "Vos 3 points à travailler, du plus au moins prioritaire.",
    "avertissement": "Ces conseils viennent de règles simples. Ils ne remplacent pas l'avis d'un enseignant, d'un service d'accompagnement ou d'un professionnel de santé."
  },
  "avertissement": "Ce score estime votre moyenne générale, ramenée sur 100. Le modèle a appris sur une enquête réelle menée dans une université du Bangladesh : il peut se tromper, surtout dans un autre système de notes. Ce n'est ni une note officielle, ni un diagnostic."
}
```

Erreur 422 : un élément par champ refusé (manquant, inconnu, non numérique, hors bornes, non
entier), avec `loc = ["body", "<champ>"]`. 503 si le modèle n'est pas entraîné.

### `GET /api/predictions/me?page=1&taille=20` — connecté

Historique de l'utilisateur connecté, le plus récent d'abord. Chaque élément
reprend la prédiction **sans** l'explication détaillée (voir `GET /{id}`).

```json
{
  "elements": [
    {
      "id": 2,
      "cree_le": "2026-12-03T20:38:37.599568Z",
      "saisie": {"heures_etude": 2.0, "heures_reseaux": 4.0, "presence": 80.0, "devoirs_a_temps": 85.0, "sommeil": 6.0, "stress": 7.0, "concentration": 60.0, "sgpa_precedent": 2.8, "semestre": 5.0, "credits": 60.0},
      "score": 63.63,
      "score_borne": false,
      "niveau": {"code": "eleve", "libelle": "Élevé", "seuils": {"faible_si_inferieur_a": 70.0, "eleve_a_partir_de": 90.0}},
      "version_modele": "9f2e13aaaf40958dd0e894067fe99e0cf01d9839fc8ac5ebc47d4cb1d65f16a6"
    }
  ],
  "total": 2,
  "page": 1,
  "taille": 1,
  "pages": 2
}
```

### `GET /api/predictions/{id}` — connecté, propriétaire

La prédiction complète, avec la même forme que la réponse de `POST /api/predictions`.
L'API répond 404 si la prédiction n'existe pas ou appartient à un autre compte,
y compris pour un administrateur, qui passe par `/api/admin/predictions`.

### `DELETE /api/predictions/{id}` — connecté, propriétaire

Réponse 204 sans corps, ou 404 dans les mêmes cas que ci-dessus.

## Recommandations

Elles viennent de règles de bonne pratique (`src/recommendations/engine.py`) : au plus trois,
de la plus à la moins prioritaire. **Aucun gain de points n'est annoncé** : dans l'enquête, les
habitudes influencent peu le score, et un modèle ne prouve pas un effet.

`origine` vaut `modele` (étude, réseaux sociaux, présence) ou `declare` (sommeil, stress,
concentration, devoirs). Pour `declare`, `contribution_shap_actuelle` est `null`.

### `GET /api/predictions/{id}/recommendations` — connecté, propriétaire

Même objet que le champ `recommandations` de la prédiction. 404 pour la prédiction d'un autre
compte ; 409 pour une prédiction faite avec un ancien modèle et sans conseils enregistrés.

### `POST /api/recommendations/simulation` — connecté

Réaction du modèle à d'autres valeurs, sans rien enregistrer. Départ : `prediction_id`, ou
`base` (saisie complète), mais pas les deux.

```json
{
  "prediction_id": 5,
  "modifications": {
    "presence": 95,
    "sommeil": 8
  }
}
```

```json
{
  "prediction_id": 5,
  "score_initial": 77.32,
  "score_simule": 79.39,
  "ecart": 2.07,
  "niveau_initial": {
    "code": "moyen",
    "libelle": "Moyen",
    "seuils": {
      "faible_si_inferieur_a": 70.0,
      "eleve_a_partir_de": 90.0
    }
  },
  "niveau_simule": {
    "code": "moyen",
    "libelle": "Moyen",
    "seuils": {
      "faible_si_inferieur_a": 70.0,
      "eleve_a_partir_de": 90.0
    }
  },
  "variations": [
    {
      "variable": "presence",
      "libelle": "Présence en cours",
      "unite": "%",
      "valeur_initiale": 80.0,
      "valeur_simulee": 95.0,
      "dans_le_calcul": true
    },
    {
      "variable": "sommeil",
      "libelle": "Heures de sommeil par nuit",
      "unite": "h",
      "valeur_initiale": 6.0,
      "valeur_simulee": 8.0,
      "dans_le_calcul": false
    }
  ],
  "avertissements": [],
  "mention": "Réaction du modèle à d'autres valeurs. Ce n'est pas la preuve qu'un changement d'habitude aurait cet effet."
}
```

`dans_le_calcul: false` : habitude déclarée, sans effet sur le score. Toujours afficher
`mention`. Erreurs : 404 (autre compte), 409 (prédiction d'un ancien formulaire), 422 par champ
sous `["body", "modifications", …]` ou `["body", "base", …]`.

## Tableau de bord

Chaque bloc indique sa `source` : `jeu_reference` (enquête), `jeu_importe` (import de
l'administrateur), `plateforme` ou `historique_personnel`. Ne jamais les mélanger.

### `GET /api/dashboard/indicators` — administrateur

Réservé à l'administrateur (403 pour un étudiant) : l'espace étudiant ne montre que ses propres résultats.

Indicateurs de l'enquête. Le sommeil et la concentration, absents de l'enquête, sont dans
`habitudes_plateforme` : agrégés, et `null` en dessous de `utilisateurs_minimum` personnes.

```json
{
  "source": {
    "type": "jeu_reference",
    "description": "Students Academic Performance Evaluation Dataset (Mendeley Data), nettoyé",
    "lignes": 1007,
    "import_id": null
  },
  "avertissement": "Indicateurs d'une enquête réelle (étudiants en informatique, Bangladesh) utilisée pour entraîner le modèle. Ils ne décrivent pas les utilisateurs de la plateforme. Les facteurs associés sont des corrélations, pas des causes.",
  "indicateurs": {
    "nombre_etudiants_analyses": 1007,
    "score_moyen_productivite": 82.31,
    "repartition_niveaux_productivite": {
      "variable": "productivity_score",
      "seuils": {
        "faible_si_inferieur_a": 70.0,
        "eleve_a_partir_de": 90.0
      },
      "niveaux": [
        {
          "niveau": "faible",
          "effectif": 179,
          "pourcentage": 17.78
        },
        {
          "niveau": "moyen",
          "effectif": 471,
          "pourcentage": 46.77
        },
        {
          "niveau": "eleve",
          "effectif": 357,
          "pourcentage": 35.45
        }
      ],
      "valeurs_renseignees": 1007,
      "valeurs_manquantes": 0
    },
    "moyenne_heures_etude": 3.13,
    "moyenne_heures_reseaux": 3.38,
    "moyenne_presence": 87.69,
    "score_par_tranche": {
      "heures_etude": [
        {
          "tranche": "0 à 1 h",
          "effectif": 135,
          "score_moyen": 83.14
        },
        {
          "tranche": "2 h",
          "effectif": 269,
          "score_moyen": 81.72
        },
        {
          "tranche": "3 h",
          "effectif": 260,
          "score_moyen": 80.46
        },
        {
          "tranche": "4 h",
          "effectif": 151,
          "score_moyen": 82.56
        },
        {
          "tranche": "5 h et plus",
          "effectif": 192,
          "score_moyen": 84.86
        }
      ],
      "heures_reseaux": [
        {
          "tranche": "0 à 1 h",
          "effectif": 150,
          "score_moyen": 83.9
        },
        {
          "tranche": "2 h",
          "effectif": 288,
          "score_moyen": 83.29
        },
        {
          "tranche": "3 h",
          "effectif": 257,
          "score_moyen": 82.46
        },
        {
          "tranche": "4 à 5 h",
          "effectif": 161,
          "score_moyen": 80.96
        },
        {
          "tranche": "6 h et plus",
          "effectif": 151,
          "score_moyen": 80.04
        }
      ],
      "presence": [
        {
          "tranche": "70 % ou moins",
          "effectif": 149,
          "score_moyen": 78.38
        },
        {
          "tranche": "71 à 80 %",
          "effectif": 119,
          "score_moyen": 77.94
        },
        {
          "tranche": "81 à 90 %",
          "effectif": 238,
          "score_moyen": 81.1
        },
        {
          "tranche": "91 à 99 %",
          "effectif": 191,
          "score_moyen": 84.75
        },
        {
          "tranche": "100 %",
          "effectif": 310,
          "score_moyen": 85.29
        }
      ]
    },
    "facteurs_les_plus_associes": [
      {
        "variable": "sgpa_precedent",
        "correlation": 0.651,
        "sens": "positif",
        "methode": "pearson"
      },
      {
        "variable": "presence",
        "correlation": 0.227,
        "sens": "positif",
        "methode": "pearson"
      },
      {
        "variable": "heures_reseaux",
        "correlation": -0.123,
        "sens": "negatif",
        "methode": "pearson"
      }
    ]
  },
  "habitudes_plateforme": {
    "source": {
      "type": "plateforme",
      "description": "Dernière saisie de chaque utilisateur, anonyme"
    },
    "utilisateurs": 2,
    "utilisateurs_minimum": 5,
    "moyenne_heures_sommeil": null,
    "repartition_niveaux_concentration": null
  }
}
```

### `GET /api/dashboard/shap-global` — administrateur

403 pour un étudiant.

Importance SHAP moyenne sur la validation, triée par rang (deux variables affichées ici).

```json
{
  "source": {
    "type": "jeu_reference",
    "description": "Étudiants de l'enquête mis de côté pour la validation",
    "lignes": 199
  },
  "methode": "moyenne des |valeurs SHAP| sur la validation",
  "unite": "points de score de productivité",
  "valeur_de_base": 82.43312643922826,
  "variables": [
    {
      "rang": 1,
      "variable": "sgpa_precedent",
      "libelle": "Moyenne du semestre précédent",
      "importance_moyenne_abs": 7.3770047988239345,
      "part_pourcent": 59.546613048756726,
      "sens": "tend à augmenter le score quand elle augmente"
    },
    {
      "rang": 2,
      "variable": "credits",
      "libelle": "Crédits validés",
      "importance_moyenne_abs": 2.20255318379784,
      "part_pourcent": 17.77883920799756,
      "sens": "tend à augmenter le score quand elle augmente"
    }
  ],
  "avertissement": "Ces contributions décrivent le calcul du modèle, appris sur une enquête auprès d'étudiants. Elles ne prouvent pas qu'une habitude cause un meilleur ou un moins bon résultat. Pour les heures d'étude et les réseaux sociaux, dont l'effet est très faible, le sens est fixé à l'entraînement.",
  "version_modele": "9f2e13aaaf40958dd0e894067fe99e0cf01d9839fc8ac5ebc47d4cb1d65f16a6"
}
```

### `GET /api/dashboard/me` — connecté

Statistiques des prédictions de l'utilisateur connecté.

```json
{
  "source": {
    "type": "historique_personnel",
    "description": "Vos prédictions enregistrées."
  },
  "avertissement": "Statistiques calculées sur vos seules prédictions enregistrées. Chaque score est une estimation du modèle à partir de vos saisies, pas une mesure.",
  "nombre_predictions": 1,
  "dernier_score": 77.32,
  "dernier_niveau": {
    "code": "moyen",
    "libelle": "Moyen",
    "seuils": {
      "faible_si_inferieur_a": 70.0,
      "eleve_a_partir_de": 90.0
    }
  },
  "derniere_prediction_le": "2026-12-16T15:30:38.104776Z",
  "variation_depuis_precedente": null,
  "score_moyen": 77.32,
  "meilleur_score": 77.32,
  "score_le_plus_bas": 77.32,
  "evolution": [
    {
      "id": 5,
      "cree_le": "2026-12-16T15:30:38.104776Z",
      "score": 77.32
    }
  ]
}
```

## Assistant

### `POST /api/assistant/questions` — connecté

Répond à une question à partir des résultats déjà calculés : prédiction et
contributions SHAP, recommandations enregistrées, statistiques personnelles,
indicateurs de l'enquête ou importance SHAP globale. Si la donnée
nécessaire manque, `donnees_manquantes` n'est pas vide et `reponse` le dit,
sans chiffre de remplacement. Le fournisseur de langage n'est pas appelé dans
ce cas.

`prediction_id` est facultatif. S'il est fourni, la prédiction doit appartenir
au compte connecté (404 sinon). Sinon, les questions sur un score utilisent la
prédiction la plus récente.

Requête : `{"question": "Pourquoi ce score ?", "prediction_id": null}`.

Réponse 200 :

```json
{
  "capacite": "explication_prediction_individuelle",
  "reponse": "Prédiction n°1 … score estimé 17,83 sur 100 …",
  "sources": [{"type": "prediction", "description": "Prédiction n°1 enregistrée sur votre compte."}],
  "donnees_manquantes": [],
  "avertissement": "Cette réponse reprend uniquement des résultats déjà calculés. Une prédiction reste une estimation, pas une mesure."
}
```

Pour une habitude (sommeil, concentration, étude…), la réponse donne la valeur saisie, sa
contribution si elle entre dans le calcul, et la tendance de l'enquête si elle y figure. Sinon,
elle dit que l'effet ne peut pas être chiffré. Les réponses sont rédigées par des modèles de
phrases ; un LLM peut être branché par `LanguageModelProvider`.

Une question vide ou composée d'espaces donne 422. Sans jeton : 401.

## Administration

Toutes ces routes répondent 403 à un étudiant. Le dernier administrateur
actif ne peut être ni supprimé, ni désactivé, ni rétrogradé (409).

### `GET /api/admin/users?page=1&taille=20&role=etudiant&actif=true&recherche=lina` — administrateur

Comptes triés par identifiant. Filtres facultatifs : `role` (`etudiant` ou
`administrateur`), `actif` (`true` ou `false`) et `recherche` (100 caractères au plus,
cherchée sans tenir compte des majuscules dans l'email et le nom ; `%` et `_` sont
pris au pied de la lettre). Réponse paginée dont les éléments ont la forme de la
réponse de `register`.

### `GET /api/admin/users/{id}` — administrateur

Un compte. 404 `{"detail": "Utilisateur introuvable."}`.

### `PATCH /api/admin/users/{id}` — administrateur

Requête (champs facultatifs) : `{"actif": false}`, `{"role": "administrateur"}`
ou les deux. Réponse 200 : le compte modifié.

### `POST /api/admin/users/{id}/password-reset` — administrateur

Force la réinitialisation du mot de passe d'un compte (compte compromis, oubli
signalé à l'administrateur). Sans corps. Effets immédiats : l'ancien mot de passe
ne fonctionne plus et toutes les sessions du compte reçoivent 401. Un lien de
réinitialisation valable 24 h (`PASSWORD_RESET_ADMIN_EXPIRE_MINUTES`) est créé ; il
n'est **pas** renvoyé dans la réponse : en développement, il est écrit dans les
journaux, à transmettre à l'utilisateur.

```json
{"message": "Mot de passe réinitialisé : l'ancien ne fonctionne plus et les sessions du compte sont fermées. Transmettre le lien de réinitialisation à l'utilisateur.", "expire_le": "2026-12-07T20:09:11Z"}
```

Erreurs : 404 compte inconnu ; 400 sur son propre compte (utiliser
`POST /api/users/me/password`).

### `DELETE /api/admin/users/{id}` — administrateur

Supprime le compte, ses prédictions et ses jetons de réinitialisation. Réponse 204.

### `GET /api/admin/predictions?page=1&taille=20&utilisateur_id=2` — administrateur

Prédictions de tous les comptes, la plus récente d'abord. Le filtre
`utilisateur_id` est facultatif ; l'API répond 404 si ce compte n'existe pas.
Les éléments sont ceux de l'historique, plus `utilisateur_id` et `utilisateur_email`.

```json
{
  "elements": [
    {
      "id": 2,
      "cree_le": "2026-12-03T20:38:37.599568Z",
      "saisie": {"heures_etude": 2.0, "heures_reseaux": 4.0, "presence": 80.0, "devoirs_a_temps": 85.0, "sommeil": 6.0, "stress": 7.0, "concentration": 60.0, "sgpa_precedent": 2.8, "semestre": 5.0, "credits": 60.0},
      "score": 63.63,
      "score_borne": false,
      "niveau": {"code": "eleve", "libelle": "Élevé", "seuils": {"faible_si_inferieur_a": 70.0, "eleve_a_partir_de": 90.0}},
      "version_modele": "9f2e13aaaf40958dd0e894067fe99e0cf01d9839fc8ac5ebc47d4cb1d65f16a6",
      "utilisateur_id": 2,
      "utilisateur_email": "etudiant@exemple.fr"
    }
  ],
  "total": 2,
  "page": 1,
  "taille": 1,
  "pages": 2
}
```

### Mise à jour des données

Import d'un CSV UTF-8 aux colonnes de `EduSmart_dataset.csv`. `data/raw` n'est jamais modifié :
un fichier validé est stocké dans `data/imports/<n°>/`. Le modèle n'est jamais réentraîné
automatiquement.

#### `POST /api/admin/dataset` — administrateur

Formulaire multipart, champ `fichier`. 201 si le fichier est valide ; 422 sinon, avec le même
corps et `rapport.erreurs` (code, colonne, numéros de ligne, jamais les valeurs) ; 413 s'il est
trop gros. Chaque envoi est tracé.

#### `GET /api/admin/dataset?page=1&taille=20` — administrateur

Historique des imports, le plus récent d'abord (mêmes champs, sans `rapport` ni
`message`), et `import_actif` : numéro de l'import qui sert les indicateurs,
`null` pour le jeu de référence `data/processed`.

#### `GET /api/admin/dataset/{id}` — administrateur

Un import avec son rapport complet et son dernier recalcul. 404 s'il n'existe pas.

#### `POST /api/admin/dataset/{id}/recalcul` — administrateur

Relance le pipeline de préparation sur `data/imports/<n°>/` (sortie dans
`processed/`), puis recalcule les indicateurs du tableau de bord et les sert
depuis cet import (`actif: true`, conservé au redémarrage). Quelques secondes.
Réponse 200 : l'import, avec

```json
"recalcul": {"statut": "reussi", "par": "admin@exemple.fr", "duree_secondes": 1.6, "dossier_prepare": "data/imports/0004/processed",
             "dimensions": {"X_entrainement": [3200, 17], "X_validation": [800, 17], "X_test": [4000, 17]},
             "indicateurs": {"nombre_etudiants_analyses": "…", "score_moyen_productivite": "…"}}
```

409 si l'import a été refusé, si des fichiers manquent, si le pipeline échoue
(l'échec est tracé dans `recalcul`) ou si un recalcul est déjà en cours.

#### `DELETE /api/admin/dataset/actif` — administrateur

Revient aux indicateurs du jeu de référence `data/processed`. Réponse 200
`{"import_actif": null, "message": "Indicateurs recalculés depuis data/processed."}`.

### Suivi de la plateforme

Ces deux routes lisent les **comptes et prédictions en base** (`source.type =
"plateforme"`), jamais l'enquête. Les afficher à part des indicateurs du
tableau de bord. Le niveau d'un utilisateur est celui de sa **dernière** prédiction.

#### `GET /api/admin/profils-faibles?page=1&taille=20&facteurs=3` — administrateur

Utilisateurs dont la dernière prédiction est de niveau faible (score < 40), du
score le plus bas au plus haut, avec les `facteurs` (1 à 6, 3 par défaut)
contributions SHAP les plus négatives. Les comptes inactifs restent listés
(`actif: false`).

```json
{
  "source": {"type": "plateforme", "description": "Comptes et prédictions enregistrés sur la plateforme (base de données)."},
  "avertissement": "Liste fondée sur la dernière prédiction de chaque utilisateur. …",
  "seuil_faible": 40.0,
  "elements": [
    {
      "utilisateur_id": 68,
      "utilisateur_email": "etudiant@exemple.fr",
      "nom_complet": "Étudiant Exemple",
      "role": "etudiant",
      "actif": true,
      "prediction_id": 68,
      "cree_le": "2026-12-06T20:09:09.461Z",
      "score": 6.71,
      "niveau": {"code": "faible", "libelle": "Faible", "seuils": {"faible_si_inferieur_a": 70.0, "eleve_a_partir_de": 90.0}},
      "facteurs_negatifs": [
        {"variable": "heures_etude", "libelle": "Heures d'étude par jour", "unite": "h", "valeur_saisie": 1.0,
         "moyenne_reference": 4.0, "contribution": -18.45, "explication": "…"},
        {"variable": "presence", "contribution": -11.18, "…": "…"},
        {"variable": "heures_reseaux", "contribution": -4.14, "…": "…"}
      ],
      "version_modele": "eeeb1939…"
    }
  ],
  "total": 1, "page": 1, "taille": 20, "pages": 1
}
```

#### `GET /api/admin/statistiques` — administrateur

Performances globales de la plateforme.

```json
{
  "source": {"type": "plateforme", "description": "…"},
  "avertissement": "Statistiques des utilisateurs de la plateforme, distinctes des indicateurs de l'enquête (page Enquête). …",
  "genere_le": "2026-12-06T20:09:14Z",
  "comptes": {"total": 3, "actifs": 3, "inactifs": 0,
              "par_role": {"administrateur": {"total": 2, "actifs": 2, "inactifs": 0},
                           "etudiant": {"total": 1, "actifs": 1, "inactifs": 0}}},
  "predictions": {"total": 2, "score_moyen": 33.82, "score_le_plus_bas": 6.71, "score_le_plus_haut": 60.93,
                  "utilisateurs_avec_prediction": 2, "moyenne_par_utilisateur": 1.0},
  "niveaux_utilisateurs": {"base": "dernière prédiction de chaque utilisateur", "utilisateurs": 2, "score_moyen": 33.82,
                           "seuils": {"faible_si_inferieur_a": 70.0, "eleve_a_partir_de": 90.0},
                           "repartition": {"faible": {"nombre": 1, "pourcentage": 50.0},
                                           "moyen": {"nombre": 0, "pourcentage": 0.0},
                                           "eleve": {"nombre": 1, "pourcentage": 50.0}}},
  "activite": {"7_jours": {"predictions": 2, "utilisateurs_actifs": 2, "nouveaux_comptes": 3},
               "30_jours": {"predictions": 2, "utilisateurs_actifs": 2, "nouveaux_comptes": 3},
               "predictions_par_jour": [{"jour": "2026-11-23", "predictions": 0}, "…", {"jour": "2026-12-06", "predictions": 2}],
               "derniere_prediction_le": "2026-12-06T20:09:09.461Z",
               "derniere_inscription_le": "2026-12-06T20:09:09.180Z"}
}
```

`score_moyen` de `predictions` porte sur toutes les prédictions ; celui de
`niveaux_utilisateurs` sur la dernière de chaque utilisateur. Les pourcentages
valent `null` quand il n'y a aucune prédiction. `predictions_par_jour` couvre les
14 derniers jours (UTC), du plus ancien au plus récent.

#### `GET /api/admin/modele` — administrateur

Lit les fichiers de `models/` (`modele_final.json`, `comparaison_modeles.json`,
`optimisation_hyperparametres.json`, `selection_variables.json`,
`shap_importance_globale.json`) pour la page « Modèle » de l'administration. 403 pour
un étudiant, 503 si un fichier manque. Extrait de la réponse :

```json
{
  "modele_choisi": {"nom": "random_forest_regressor", "libelle": "Random Forest",
                    "hyperparametres": {"min_samples_leaf": 2, "max_features": 0.8, "max_depth": 12},
                    "date_entrainement": "2026-12-16T16:22:45+00:00",
                    "variables": [{"variable": "sgpa_precedent", "libelle": "Moyenne du semestre précédent"}, "…"]},
  "raison_du_choix": {"regle": "Le modèle qui a la plus faible RMSE de validation croisée fixe la référence. …",
                      "meilleure_rmse_validation_croisee": "XGBoost",
                      "quasi_egaux": ["Random Forest", "XGBoost"]},
  "lignes": {"entrainement": 808, "validation": 199},
  "modeles": [{"nom": "random_forest_regressor", "libelle": "Random Forest", "retenu": true,
               "rmse_validation_croisee": 6.232428217860073, "rmse_validation_croisee_ecart_type": 0.5600038719618223,
               "mae": 4.38173099808757, "rmse": 6.491152825618911, "r2": 0.746815989171505,
               "r2_sans_note_precedente": 0.08406797008239186}, "…"],
  "importance": [{"rang": 1, "variable": "sgpa_precedent", "libelle": "Moyenne du semestre précédent",
                  "part_pourcent": 59.546613048756726, "sens": "tend à augmenter le score quand elle augmente"}, "…"],
  "variables_ecartees": ["…", {"variable": "anglais", "libelle": "Niveau d'anglais",
                                "raison": "exclue volontairement du modèle (VARIABLES_EXCLUES)"}],
  "limites": ["…"]
}
```
