# Synthèse pour le rapport et la soutenance

## Problématique

Exploiter des données **comportementales, académiques et personnelles** pour prédire la
productivité d'un étudiant, identifier les facteurs qui l'influencent et proposer des conseils.

## Pourquoi les données ont changé

Le jeu Kaggle de départ était synthétique : sa cible était une formule linéaire exacte de six
variables, d'où un R² proche de 1 sans intérêt. Il est remplacé par une **enquête réelle** auprès
d'étudiants (voir [data/README.md](../data/README.md)).

## Résultats

Scores mesurés sur 199 étudiants mis de côté (808 pour l'entraînement) :

| Modèle optimisé | RMSE validation croisée | MAE | RMSE | R² |
| --- | --- | --- | --- | --- |
| Régression linéaire | 8,17 | 6,77 | 8,35 | 0,58 |
| Arbre de décision | 6,99 | 5,07 | 7,50 | 0,66 |
| **Random Forest (retenu)** | 6,23 | 4,38 | 6,49 | **0,75** |
| XGBoost | 6,12 | 4,40 | 6,52 | 0,74 |

La forêt et XGBoost sont quasi à égalité en validation croisée : la règle fixée à l'avance garde
le plus simple. Intervalle de confiance à 95 % du R² : 0,66 à 0,81.

Six variables entrent dans le modèle : moyenne du semestre précédent, crédits, présence, semestre,
heures d'étude et heures de réseaux sociaux. Le niveau d'anglais reste dans le fichier de l'enquête
mais n'est plus utilisé (`VARIABLES_EXCLUES`, dans `src/data_processing/contract.py`).

**À dire honnêtement :**

- la note du semestre précédent pèse environ 60 % du modèle, les heures d'étude environ 4 %. Sans cette
  note, le R² tombe sous 0,1 : dans cette enquête, les habitudes seules prédisent très peu ;
- les conseils viennent donc de règles de bonne pratique, sans gain de points annoncé ;
- le sens de l'étude et des réseaux sociaux est fixé à l'entraînement (`CONTRAINTES_MONOTONES`).

## Choix à savoir expliquer

| Question du jury | Réponse |
| --- | --- |
| Qu'est-ce que la productivité ici ? | La moyenne générale ramenée sur 100 : une productivité académique, mesurable. |
| Pourquoi des groupes dans la validation ? | Des étudiants déclarent exactement les mêmes notes. S'ils étaient des deux côtés, le score serait gonflé. |
| Pourquoi Random Forest et pas XGBoost ? | Performances quasi égales ; la règle, écrite avant, garde le plus simple. |
| Pourquoi garder les heures d'étude, peu utiles au modèle ? | La problématique demande de mesurer leur effet. Le constater faible est un résultat. |
| Pourquoi pas de « +4 points si… » ? | Une corrélation n'est pas une cause. Annoncer un gain serait trompeur. |
| Où sont le sommeil et le stress ? | Absents de l'enquête : saisis dans l'application, utilisés pour les conseils, jamais pour le score. |
| Et la vie privée ? | Santé, handicap, revenu, genre écartés ; moyennes de la plateforme affichées à partir de 5 personnes. |

## Ce que fait la plateforme

Comptes et deux rôles, prédiction expliquée par SHAP, au plus trois conseils, simulation,
historique, tableau de bord interactif, assistant qui répond aux questions du cahier des charges
à partir des résultats stockés, import de données et suivi par l'administrateur.

## Limites

- Réponses déclarées, une seule université du Bangladesh : le modèle n'est pas validé au Maroc.
- Notes sur 4 : la conversion d'une note sur 20 est approximative.
- La relation entre la note précédente et la moyenne générale est irrégulière autour de 3 sur 4,
  sans doute à cause de réponses approximatives.
- L'assistant n'utilise pas encore de LLM.

## Adaptation du cahier des charges

Sections à modifier : 2 (source et variables), 3.2 (import), 9 et 10 (mentions de Kaggle). La
problématique ne change pas.
