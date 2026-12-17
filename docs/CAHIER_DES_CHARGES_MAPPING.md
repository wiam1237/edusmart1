# Cahier des charges — matrice de traçabilité

Chaque exigence, le fichier qui la réalise et son état réel. « Adapté » : réalisé autrement que
prévu, parce que le jeu Kaggle synthétique a été remplacé par une enquête réelle.

## Objectifs et modules

| Section | Exigence | Réalisation | État |
| --- | --- | --- | --- |
| 1.3 | Analyser les habitudes et les comportements | `notebooks/01_analyse_exploratoire.ipynb`, `src/exploratory_analysis/indicators.py` | Prêt |
| 1.3 | Détecter les profils à faible productivité | `backend/app/services/plateforme.py`, `/admin/profils-faibles` | Prêt |
| 2 | Source et variables | `data/README.md` | **Adapté** : enquête Mendeley au lieu de Kaggle ; sommeil, stress, concentration saisis dans la plateforme |
| 3.1 | Comptes, rôles, profil, réinitialisation du mot de passe | `backend/app/api/routes/auth.py`, `utilisateurs.py`, `admin.py` | Prêt ; pas d'envoi d'email en production |
| 3.1 | Étudiant : mettre à jour ses habitudes | `/predire`, pré-rempli avec la dernière saisie | Prêt |
| 3.2 | Importer, vérifier, nettoyer, encoder, normaliser, séparer, stocker | `src/data_processing/pipeline.py` | Prêt |
| 3.2 | Mise à jour des données par l'administrateur | `backend/app/services/jeux_donnees.py`, `/admin/donnees` | Prêt ; réentraînement manuel |
| 3.3 | Distribution, habitudes d'étude, usage numérique, facteurs | `notebooks/01_analyse_exploratoire.ipynb` | Prêt |
| 3.3 | Influence du sommeil, du stress et de la concentration sur la productivité | — | **Non mesurable** avec cette enquête |
| 3.3 | Nombre d'étudiants, score moyen, niveaux, heures d'étude, facteurs | `GET /api/dashboard/indicators` | Prêt |
| 3.3 | Moyenne de sommeil, niveaux de concentration | `habitudes_plateforme`, à partir de 5 utilisateurs | **Adapté** : utilisateurs de la plateforme |
| 3.3 | Tableau de bord interactif | Administration : `frontend/src/pages/admin/VueEnsemblePage.jsx`, `EnquetePage.jsx`, `ModelePage.jsx` ; étudiant : `pages/ProgresPage.jsx` (ses seuls résultats) | Prêt |
| 3.4 A | Sélection des variables, hyperparamètres | `src/machine_learning/selection.py`, `tuning.py` | Prêt |
| 3.4 B | Linear Regression, Decision Tree, Random Forest, XGBoost | `src/machine_learning/training.py` | Prêt |
| 3.4 C | MAE, MSE, RMSE, R² | `src/evaluation/metrics.py` | Prêt |
| 3.4 D | Prédiction par formulaire, niveau, facteurs, interprétation | `POST /api/predictions`, `frontend/src/pages/PredictionPages.jsx` | Prêt |
| 3.4 E | SHAP | `src/explainability/shap_explainer.py` | Prêt |
| 3.5 | Recommandations par règles et facteurs du modèle | `src/recommendations/engine.py` : étude, réseaux, sommeil, concentration, devoirs, stress, présence | Prêt, sans gain de points annoncé |
| 3.6 | Assistant : les six questions d'exemple | `backend/app/services/assistant/`, `backend/tests/test_assistant.py` | Prêt |
| 3.6, 5 | API LLM ou modèle open source | `LanguageModelProvider` (`provider.py`) | **À faire** : réponses composées par des modèles de phrases |

## Exigences techniques et critères de validation

| Section | Exigence | Réalisation | État |
| --- | --- | --- | --- |
| 4, 5 | FastAPI, React, PostgreSQL, Docker | `backend/`, `frontend/`, `docker-compose.yml` | Prêt |
| 6 | Sécurité et données personnelles | Argon2, JWT, rôles vérifiés côté serveur ; données sensibles écartées ; agrégats à partir de 5 personnes | Prêt |
| 6 | Évaluation rigoureuse | Validation croisée par groupes, référence à la moyenne, étude sans la note précédente | Prêt |
| 6 | Historique conservé | Table `predictions`, migrations 0001 à 0005 | Prêt |
| 9 | Import des fichiers Kaggle | Remplacé par `EduSmart_dataset.csv` | **Adapté** : à modifier dans le cahier des charges |
| 10 | Distinguer données d'entraînement et saisies | Champ `source` dans chaque réponse de l'API | Prêt |

## Règles à respecter dans la suite

- Ne pas présenter une prédiction comme un résultat certain, ni un conseil comme un gain garanti.
- Ne pas présenter les chiffres de l'enquête comme ceux des utilisateurs.
- Ne pas utiliser de données générées pour entraîner le modèle.
- Ne pas faire répondre l'assistant avec un chiffre qui n'est pas stocké.
- Ne jamais renvoyer ni journaliser un mot de passe.
