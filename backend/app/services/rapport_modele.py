"""Rapport du modèle pour l'administrateur (``GET /api/admin/modele``).

Tous les chiffres sont lus dans les fichiers JSON de ``models/`` écrits par l'entraînement :
rien n'est recalculé ni écrit à la main.

- ``optimisation_hyperparametres.json`` : les 4 modèles optimisés (validation croisée et
  validation), la règle de choix et le modèle choisi ;
- ``comparaison_modeles.json`` : R² de chaque modèle sans la note du semestre précédent ;
- ``selection_variables.json`` : variables gardées et écartées, avec la raison ;
- ``modele_final.json`` (déjà chargé) : réglages, variables, limites ;
- ``shap_importance_globale.json`` (déjà chargé) : importance des variables.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.services.prediction import ModeleIndisponible, obtenir_modele

LIBELLES_MODELES = {
    "linear_regression": "Régression linéaire",
    "decision_tree_regressor": "Arbre de décision",
    "random_forest_regressor": "Random Forest",
    "xgboost_regressor": "XGBoost",
}
COMMANDE = "python -m src.machine_learning.tuning (depuis la racine du dépôt)"
RAISON_EXCLUSION = "exclue volontairement du modèle (VARIABLES_EXCLUES)"


def _lire(dossier: Path, nom: str, commande: str = COMMANDE) -> dict[str, Any]:
    chemin = dossier / nom
    if not chemin.is_file():
        raise ModeleIndisponible(f"{nom} absent de {dossier}. Lancer : {commande}.")
    return json.loads(chemin.read_text(encoding="utf-8"))


def _libelle_variable(nom: str) -> str:
    from src.explainability.shap_explainer import LIBELLES

    return LIBELLES.get(nom, {}).get("libelle", nom)


def rapport() -> dict[str, Any]:
    """Comparaison des 4 modèles, modèle choisi et raison, importance des variables, limites."""
    charge = obtenir_modele()
    dossier = charge.dossier_modeles
    optimisation = _lire(dossier, "optimisation_hyperparametres.json")
    comparaison = _lire(dossier, "comparaison_modeles.json", "python -m src.machine_learning.training")
    selection = _lire(dossier, "selection_variables.json", "python -m src.machine_learning.selection")
    from src.data_processing.contract import VARIABLES_EXCLUES

    meta = charge.metadonnees
    choix = optimisation["choix"]
    sans_note = comparaison.get("sans_note_precedente", {}).get("modeles", {})
    modeles = []
    for nom in choix["classement_rmse_cv"]:
        resultat = optimisation["modeles"][nom]
        validation = resultat["validation"]
        modeles.append({
            "nom": nom,
            "libelle": LIBELLES_MODELES.get(nom, nom),
            "retenu": nom == meta["nom_modele"],
            "rmse_validation_croisee": resultat["rmse_cv_moyenne"],
            "rmse_validation_croisee_ecart_type": resultat["rmse_cv_ecart_type"],
            "mae": validation["mae"],
            "rmse": validation["rmse"],
            "r2": validation["r2"],
            "r2_sans_note_precedente": sans_note.get(nom, {}).get("validation", {}).get("r2"),
        })
    votes = {ligne["variable"]: ligne["votes"] for ligne in selection["tableau"]}
    ecartees = [
        {"variable": v, "libelle": _libelle_variable(v),
         "raison": f"retenue par {votes.get(v, 0)} méthode(s) de sélection sur 4 (il en faut 3)"}
        for v in selection["variables_ecartees"]
    ] + [
        {"variable": v, "libelle": _libelle_variable(v), "raison": RAISON_EXCLUSION}
        for v in VARIABLES_EXCLUES
    ]
    return {
        "modele_choisi": {
            "nom": meta["nom_modele"],
            "libelle": LIBELLES_MODELES.get(meta["nom_modele"], meta["nom_modele"]),
            "hyperparametres": meta["hyperparametres"],
            "date_entrainement": meta.get("date_entrainement"),
            "variables": [{"variable": v["nom"], "libelle": _libelle_variable(v["nom"])} for v in meta["variables"]],
        },
        "raison_du_choix": {
            "regle": choix["regle"],
            "meilleure_rmse_validation_croisee": LIBELLES_MODELES.get(
                choix["meilleure_rmse_cv"], choix["meilleure_rmse_cv"]),
            "quasi_egaux": [LIBELLES_MODELES.get(n, n) for n in choix["quasi_egaux"]],
        },
        "lignes": optimisation["parametres"]["lignes"],
        "modeles": modeles,
        "importance": [
            {k: v[k] for k in ("rang", "variable", "libelle", "part_pourcent", "sens")}
            for v in charge.importance_globale["variables"]
        ],
        "variables_ecartees": ecartees,
        "limites": [l for l in (*meta.get("limites", []), charge.importance_globale.get("avertissement")) if l],
    }
