"""Analyses exploratoires et indicateurs du tableau de bord (``indicators``)."""

PLANNED_ANALYSES = (
    "distribution_scores_productivite",
    "habitudes_etude",
    "utilisation_reseaux_sociaux",
    "influence_presence",
    "facteurs_associes_productivite",
)

# Calculés sur l'enquête. Le sommeil et la concentration, absents de l'enquête, viennent des
# saisies de la plateforme (backend/app/services/indicateurs.py, habitudes_plateforme).
DASHBOARD_INDICATORS = (
    "nombre_etudiants_analyses",
    "score_moyen_productivite",
    "repartition_niveaux_productivite",
    "moyenne_heures_etude",
    "moyenne_heures_reseaux",
    "moyenne_presence",
    "score_par_tranche",
    "facteurs_les_plus_associes",
)
