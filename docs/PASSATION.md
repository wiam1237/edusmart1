# Note de passation

Pour reprendre EduSmart sans avoir suivi le début : ce qui est livré, comment tout relancer
depuis un clone neuf et ce que le frontend doit savoir. Détail des routes : [API.md](API.md).
Résultats et arguments de soutenance : [SYNTHESE.md](SYNTHESE.md).

## 1. Ce qui est livré

| Bloc | Contenu | Où |
| --- | --- | --- |
| Données | Enquête nettoyée, pipeline, séparation par groupes | `data/README.md`, `src/data_processing/` |
| Analyse | Analyse exploratoire, indicateurs | `notebooks/01_analyse_exploratoire.ipynb`, `src/exploratory_analysis/indicators.py` |
| Modèle | Comparaison des 4 modèles, sélection, optimisation, modèle final | `src/machine_learning/`, `notebooks/02_modelisation.ipynb` |
| SHAP | Importance globale, explication de chaque prédiction | `src/explainability/shap_explainer.py`, `notebooks/03_explicabilite.ipynb` |
| Recommandations | Règles de bonne pratique, au plus 3 conseils, sans gain annoncé | `src/recommendations/engine.py` |
| API | Comptes, prédiction, simulation, historique, tableau de bord, assistant, administration | `backend/app/`, migrations 0001 à 0005 |
| Tests | 288 tests backend (dont un parcours complet), 19 tests frontend | `backend/tests/` |

## 2. Écrans livrés

Deux espaces séparés. Après connexion, chacun arrive sur son accueil ; une adresse de
l'autre espace renvoie vers son propre accueil (`frontend/src/lib/routes.js`, testé dans
`routes.test.js`). L'API applique la même règle (403).

1. **Commun** : `/connexion`, `/inscription`, `/mot-de-passe-oublie`,
   `/reinitialiser-mot-de-passe?jeton=…`, `/profil`.
2. **Espace étudiant** (menu : Accueil, Nouvelle prédiction, Historique, Mes progrès,
   Assistant, Profil) : `/` (dernier score, évolution, conseil prioritaire), `/predire`
   (formulaire construit depuis `GET /api/predictions/schema`, champs groupés),
   `/predictions/{id}` (score sur 100, comparaison avec la prédiction précédente, facteurs,
   conseils, « Et si… »), `/historique`, `/progres` (courbe personnelle ; ancien
   `/tableau-de-bord` redirigé), `/assistant`. L'étudiant ne voit que ses propres données :
   ni statistiques de l'enquête, ni corrélations, ni importance globale du modèle.
3. **Administration** (menu : Vue d'ensemble, Étudiants à accompagner, Comptes,
   Prédictions, Données, Enquête, Modèle, Profil) : `/admin`, `/admin/accompagnement`,
   `/admin/comptes` (recherche, filtres rôle et état, confirmations),
   `/admin/predictions`, `/admin/donnees`, `/admin/enquete`, `/admin/modele`
   (lit `GET /api/admin/modele`).
4. **Assistant** : `POST /api/assistant/questions`. La réponse ne cite que des résultats
   stockés et le dit quand une donnée manque (`backend/tests/test_assistant.py`).
5. **Tests et déploiement** : `npm test` dans `frontend/` ; image de production
   `frontend/Dockerfile.prod` et `docker compose -f docker-compose.prod.yml`
   (`ENVIRONMENT=production`, clé JWT réelle).

## 3. Tout relancer depuis un clone neuf

Prérequis : Python 3.12, Node.js 22, Git, Docker Desktop démarré (voir le README).
Toutes les commandes partent de la racine du dépôt, sauf indication contraire.

1. Configuration :

   ```bash
   cp .env.example .env            # Windows : Copy-Item .env.example .env
   ```

   Changer `POSTGRES_PASSWORD` et reporter la même valeur dans `DATABASE_URL`.

2. Environnement Python :

   ```bash
   python3.12 -m venv .venv        # Windows : py -3.12 -m venv .venv
   source .venv/bin/activate       # Windows : .\.venv\Scripts\Activate.ps1
   python -m pip install --upgrade pip
   python -m pip install -r requirements.txt
   python -m pip install -r backend/requirements.txt
   ```

3. Données : `data/raw/EduSmart_dataset.csv` est dans le dépôt, rien à télécharger.

4. Données, modèle et SHAP (dans cet ordre, quelques minutes au total) :

   ```bash
   python -m src.data_processing.pipeline
   python -m src.machine_learning.training
   python -m src.machine_learning.selection
   python -m src.machine_learning.tuning
   python -m src.machine_learning.model_store
   python -m src.explainability.shap_explainer
   python -m src.recommendations.engine          # démonstration, n'écrit rien
   ```

5. PostgreSQL :

   ```bash
   docker compose up postgres -d
   ```

   **Port** : PostgreSQL est publié sur **5436** (5432 à 5435 sont souvent pris par
   d'autres projets). Si 5436 est pris aussi, changer `POSTGRES_PORT` dans `.env` et le
   port de `DATABASE_URL`, puis relancer la commande. Toujours vérifier que
   `DATABASE_URL` vise bien le conteneur `pfa-postgres` avant une migration.

6. Tables (migrations Alembic) :

   ```bash
   cd backend
   python -m alembic upgrade head   # doit afficher 0005 avec : python -m alembic current
   ```

7. Premier administrateur (toujours depuis `backend/`) :

   ```bash
   python -m app.scripts.creer_admin
   ```

   Email, nom et mot de passe sont demandés dans le terminal. Ne jamais écrire ce mot
   de passe dans un fichier du dépôt.

8. API (toujours depuis `backend/`) :

   ```bash
   python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8001
   ```

   Vérifier http://127.0.0.1:8001/api/health : `"database": "up"` et `"modele": "up"`.
   Si `modele` vaut `"down"`, l'étape 4 n'a pas été faite : le journal de l'API dit
   quelle commande lancer.

9. Documentation interactive : http://127.0.0.1:8001/docs. S'inscrire
   (`POST /api/auth/register`), cliquer sur **Authorize** (email dans `username`), puis
   essayer les routes. Le parcours conseillé est dans le README (« Tester le parcours
   dans /docs »).

10. Frontend (autre terminal) :

    ```bash
    cd frontend
    npm ci
    npm run dev                      # http://127.0.0.1:5173
    ```

11. Tests (depuis `backend/`) : `python -m pytest` (288 tests, environ 4 minutes).

Variante tout Docker : `docker compose up --build` après l'étape 4. L'image de l'API
n'embarque pas le modèle : `src/`, `models/` et `data/processed/` sont montés en lecture
seule, il faut donc les avoir générés avant. `data/raw/` est monté en lecture seule et
`data/imports/` en écriture (imports de l'administrateur).

### Réentraîner le modèle sur un fichier importé (manuel)

L'API valide, stocke et recalcule les indicateurs d'un import, mais ne remplace **jamais** le
modèle. Pour réentraîner sur l'import n°4 : sauvegarder `models/` et `data/processed/`, puis

```bash
# Windows (PowerShell) : $env:EDUSMART_DOSSIER_BRUT = "data/imports/0004"
export EDUSMART_DOSSIER_BRUT=data/imports/0004
```

relancer les six premières commandes de l'étape 4, relire `models/modele_final.json`, retirer la
variable (`Remove-Item Env:EDUSMART_DOSSIER_BRUT`) et redémarrer l'API.

## 4. Le formulaire de prédiction

Le construire à partir de `GET /api/predictions/schema` : les champs dépendent du modèle entraîné.

| Champs | Rôle (`source`) |
| --- | --- |
| Heures d'étude, réseaux sociaux, présence, moyenne du semestre précédent (sur 4), semestre, crédits | `modele` : calcul du score |
| Sommeil, stress, concentration, devoirs rendus à temps | `declare` : conseils seulement |

## 5. Échelles et lecture des résultats

- **Score** : moyenne générale estimée, ramenée sur 100.
- **Niveaux** : `faible` sous 70, `moyen` de 70 à moins de 90, `eleve` à partir de 90 (quartiles de
  l'enquête, arrondis).
- **SHAP** : `valeur_de_base` + somme des contributions = `score_brut`, à un centième près.
- **Recommandations** : au plus 3, par priorité, sans gain annoncé.
- **Simulation** : réaction du modèle, pas preuve d'un effet. Afficher sa `mention`.

## 6. Authentification côté frontend

1. **Connexion** : `POST /api/auth/login` en **formulaire** (`application/x-www-form-urlencoded`),
   champs `username` (l'email) et `password` :

   ```js
   const corps = new URLSearchParams({ username: email, password: motDePasse });
   const reponse = await fetch("/api/auth/login", { method: "POST", body: corps });
   const { access_token, expires_in } = await reponse.json();
   ```

2. **Appels protégés** : en-tête `Authorization: Bearer <access_token>`.
3. **Durée** : `expires_in` secondes, une heure par défaut (`JWT_EXPIRE_MINUTES`). Pas de
   jeton de rafraîchissement : à l'expiration, l'API répond 401 et le frontend renvoie
   vers la connexion.
4. **Erreurs** : 401 = jeton absent, invalide, expiré, compte supprimé ou mot de passe
   réinitialisé depuis la connexion ; 403 = compte
   désactivé ou route administrateur pour un étudiant ; 404 sur la prédiction d'un autre
   compte ; 422 = champs refusés ; 503 = modèle ou données absents côté serveur.
5. **Rôles** : `etudiant` et `administrateur` seulement. L'inscription crée toujours un
   étudiant ; un administrateur est créé par `python -m app.scripts.creer_admin`.

**CORS et proxy, déjà configurés** : le serveur Vite proxifie `/api` vers
`http://127.0.0.1:8001` (`frontend/vite.config.js`, `PROXY_TARGET` dans Docker). Le
frontend appelle donc `/api/...` sans hôte (`VITE_API_BASE_URL` vide). L'API autorise
aussi `http://localhost:5173` et `http://127.0.0.1:5173` (`CORS_ORIGINS` dans `.env`)
pour un appel direct.

## 7. Limites connues

- Enquête déclarative, une seule université du Bangladesh ; notes sur 4.
- La note précédente pèse environ 60 % du modèle ; les habitudes seules prédisent très peu.
- Sommeil, stress et concentration sont hors du modèle.
- L'assistant n'utilise pas encore de LLM.
- Pas de service d'email : le lien de réinitialisation est écrit dans les journaux en développement.
- Les prédictions faites avec l'ancien modèle restent dans l'historique (migration 0005), sans
  conseils ni simulation. Leurs scores ne sont pas comparables aux nouveaux : les supprimer si ce
  sont des essais.
