# Données

## Source

**Students Academic Performance Evaluation Dataset**, A. T. Rahman, S. Lamia, A. H. Shishir et
M. M. Barsa, Mendeley Data, 2024, DOI [10.17632/dc3797vf3t.1](https://data.mendeley.com/datasets/dc3797vf3t/1),
licence CC BY 4.0. Enquête en ligne : 1 194 étudiants en informatique d'une université privée du
Bangladesh, 31 colonnes.

`raw/EduSmart_dataset.csv` en est la version nettoyée : **1 007 étudiants, 15 colonnes**. Il est
versionné dans le dépôt (41 Ko). Pour le refaire depuis l'Excel original :

```bash
python -m src.data_processing.construire_jeu chemin/Students_Performance_data_set.xlsx
```

| Étape du nettoyage | Lignes restantes |
| --- | --- |
| Fichier original | 1 194 |
| Moyenne générale inférieure à 1 retirée (surtout 1er semestre, sans note) | 1 153 |
| Couple SGPA 2,68 / CGPA 3,15 retiré : 140 réponses identiques, remplissage probable | 1 013 |
| Presque-doublons retirés (mêmes notes, crédits, semestre, genre, âge et années) | 1 007 |

## Colonnes

| Famille | Colonne | Sens |
| --- | --- | --- |
| Comportementale | `heures_etude`, `sessions_etude` | Étude par jour : heures, nombre de sessions |
| Comportementale | `heures_reseaux` | Heures de réseaux sociaux par jour |
| Comportementale | `heures_competences` | Heures de développement de compétences par jour |
| Comportementale | `activites`, `en_ligne` | Activités parascolaires ; préférence pour les cours en ligne (1 = oui) |
| Académique | `presence` | Présence en cours (%) |
| Académique | `suivi_enseignant` | Suivi avec un enseignant (1 = oui) |
| Académique | `semestre`, `credits` | Semestre en cours, crédits validés |
| Académique | `sgpa_precedent` | Moyenne du semestre précédent, sur 4 |
| Personnelle | `age`, `ordinateur` | Âge ; ordinateur personnel (1 = oui) |
| Personnelle | `anglais` | 0 débutant, 1 intermédiaire, 2 avancé. Gardée dans le fichier, écartée du modèle (`VARIABLES_EXCLUES`) |
| **Cible** | `productivity_score` | Moyenne générale (CGPA) ramenée sur 100 |

**Colonnes écartées :** santé, handicap, situation relationnelle, revenu et genre (données
sensibles) ; bourse au mérite et probation (conséquences des notes, donc fuite de la cible).

## Limites à connaître

- Réponses déclarées, une seule université, une seule filière.
- La cible mesure une **productivité académique**. Elle contient sans doute en partie la note du
  semestre précédent.
- **Sommeil, stress et concentration sont absents.** Ils sont saisis dans la plateforme et ne
  servent qu'aux conseils et aux statistiques des utilisateurs.

## Fichiers produits (non versionnés)

`python -m src.data_processing.pipeline` écrit dans `processed/` : `X_train.csv`, `y_train.csv`,
`groupes_train.csv`, `X_validation.csv`, `y_validation.csv`, `jeu_nettoye.csv` (source du tableau
de bord) et `rapport_preparation.json`. Les étapes suivantes écrivent dans `models/`.
