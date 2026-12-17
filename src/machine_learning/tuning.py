"""Optimisation des hyperparamètres des quatre modèles, puis choix du modèle final.

Point d'entrée : ``python -m src.machine_learning.tuning``, après la sélection des variables.
Écrit ``models/optimisation_hyperparametres.json``.

Recherche par validation croisée à 5 plis **par groupes** sur l'entraînement seul. Chaque
meilleur réglage est ensuite mesuré une fois sur la validation, qui n'intervient ni dans la
recherche ni dans le choix (voir ``REGLE_CHOIX``).
"""

from __future__ import annotations

import argparse
import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import GridSearchCV, RandomizedSearchCV
from sklearn.tree import DecisionTreeRegressor
from xgboost import XGBRegressor

from src.evaluation.metrics import calculer_metriques
from src.machine_learning.registry import CANDIDATE_MODELS
from src.machine_learning.selection import NOM_SELECTION
from src.machine_learning.training import (
    N_PLIS,
    RANDOM_STATE,
    charger_donnees_preparees,
    contraindre,
    plis_par_groupes,
)
from src.paths import project_root

NOM_OPTIMISATION = "optimisation_hyperparametres.json"
# Du plus simple au plus complexe : départage des performances quasi égales.
ORDRE_DE_SIMPLICITE = CANDIDATE_MODELS
REGLE_CHOIX = (
    "Le modèle qui a la plus faible RMSE de validation croisée fixe la référence. Ceux qui la dépassent de moins "
    "d'un écart-type entre plis sont jugés quasi égaux ; parmi eux, on garde le plus simple (régression linéaire, "
    "arbre, forêt, XGBoost). La validation n'intervient pas dans ce choix."
)


@dataclass(frozen=True)
class Recherche:
    """Un modèle de départ, sa grille et, pour un tirage aléatoire, le nombre d'essais."""

    estimateur: BaseEstimator
    grille: dict[str, list[Any]]
    n_iter: int | None = None


def construire_recherches(random_state: int = RANDOM_STATE) -> dict[str, Recherche]:
    return {
        "linear_regression": Recherche(LinearRegression(), {"fit_intercept": [True]}),
        "decision_tree_regressor": Recherche(
            DecisionTreeRegressor(random_state=random_state),
            {"max_depth": [3, 4, 5, 6, 8], "min_samples_leaf": [5, 10, 20, 40]},
        ),
        "random_forest_regressor": Recherche(
            RandomForestRegressor(random_state=random_state, n_jobs=1, n_estimators=300),
            {"min_samples_leaf": [2, 3, 5, 8], "max_features": [0.4, 0.6, 0.8, 1.0], "max_depth": [8, 12, None]},
            n_iter=16,
        ),
        "xgboost_regressor": Recherche(
            XGBRegressor(tree_method="hist", n_jobs=1, random_state=random_state),
            {"n_estimators": [150, 300, 500], "max_depth": [2, 3, 4], "learning_rate": [0.02, 0.04, 0.08],
             "subsample": [0.7, 0.85, 1.0], "colsample_bytree": [0.6, 0.8, 1.0]},
            n_iter=24,
        ),
    }


def optimiser_modele(
    recherche: Recherche, X: pd.DataFrame, y: pd.Series, groupes: pd.Series, random_state: int = RANDOM_STATE
) -> GridSearchCV | RandomizedSearchCV:
    """Cherche le meilleur réglage et le réajuste sur tout l'entraînement."""
    options = dict(scoring="neg_root_mean_squared_error", cv=plis_par_groupes(random_state=random_state), n_jobs=-1)
    if recherche.n_iter is None:
        cherche = GridSearchCV(contraindre(recherche.estimateur, list(X.columns)), recherche.grille, **options)
    else:
        cherche = RandomizedSearchCV(
            contraindre(recherche.estimateur, list(X.columns)), recherche.grille, n_iter=recherche.n_iter, random_state=random_state, **options)
    return cherche.fit(X, y, groups=groupes)


def choisir_meilleur(resultats: dict[str, Any]) -> dict[str, Any]:
    """Applique ``REGLE_CHOIX`` aux scores de validation croisée."""
    meilleur = min(resultats, key=lambda n: resultats[n]["rmse_cv_moyenne"])
    limite = resultats[meilleur]["rmse_cv_moyenne"] + resultats[meilleur]["rmse_cv_ecart_type"]
    quasi_egaux = [n for n in ORDRE_DE_SIMPLICITE if n in resultats and resultats[n]["rmse_cv_moyenne"] <= limite]
    return {
        "regle": REGLE_CHOIX,
        "meilleure_rmse_cv": meilleur,
        "limite_quasi_egalite": limite,
        "quasi_egaux": quasi_egaux,
        "modele_choisi": quasi_egaux[0],
        "classement_rmse_cv": sorted(resultats, key=lambda n: resultats[n]["rmse_cv_moyenne"]),
    }


def charger_variables_retenues(dossier_modeles: Path | None = None) -> list[str]:
    """Variables retenues par la sélection (models/selection_variables.json)."""
    chemin = (dossier_modeles or project_root() / "models") / NOM_SELECTION
    if not chemin.is_file():
        raise FileNotFoundError(f"{chemin} absent. Lancer d'abord : python -m src.machine_learning.selection")
    selection = json.loads(chemin.read_text(encoding="utf-8"))
    if not selection.get("selection_confirmee"):
        raise ValueError("La sélection des variables n'est pas confirmée : optimisation non lancée.")
    return list(selection["variables_retenues"])


@dataclass
class ResultatOptimisation:
    rapport: dict[str, Any]
    meilleurs: dict[str, BaseEstimator]
    predictions_validation: dict[str, np.ndarray]


def executer_optimisation(
    dossier_prepare: Path | None = None, dossier_modeles: Path | None = None,
    random_state: int = RANDOM_STATE, recherches: dict[str, Recherche] | None = None,
) -> ResultatOptimisation:
    """Optimise sur l'entraînement, choisit, mesure une fois sur la validation, écrit le JSON."""
    dossier_modeles = dossier_modeles or project_root() / "models"
    variables = charger_variables_retenues(dossier_modeles)
    donnees = charger_donnees_preparees(dossier_prepare).restreindre(variables)
    recherches = recherches if recherches is not None else construire_recherches(random_state)
    debut = time.perf_counter()
    resultats: dict[str, Any] = {}
    meilleurs: dict[str, BaseEstimator] = {}
    predictions: dict[str, np.ndarray] = {}
    for nom in CANDIDATE_MODELS:
        cherche = optimiser_modele(
            recherches[nom], donnees.X_entrainement, donnees.y_entrainement, donnees.groupes, random_state)
        meilleurs[nom] = cherche.best_estimator_
        predictions[nom] = np.asarray(cherche.best_estimator_.predict(donnees.X_validation), dtype=float)
        resultats[nom] = {
            "grille": recherches[nom].grille,
            "combinaisons_testees": len(cherche.cv_results_["params"]),
            "meilleurs_parametres": cherche.best_params_,
            "rmse_cv_moyenne": float(-cherche.best_score_),
            "rmse_cv_ecart_type": float(cherche.cv_results_["std_test_score"][cherche.best_index_]),
            "validation": calculer_metriques(donnees.y_validation, predictions[nom]),
        }
    rapport = {
        "parametres": {
            "variables": variables,
            "n_plis": N_PLIS,
            "random_state": random_state,
            "scoring": "RMSE, validation croisée par groupes",
            "lignes": {"entrainement": len(donnees.X_entrainement), "validation": len(donnees.X_validation)},
            "duree_totale_s": time.perf_counter() - debut,
        },
        "choix": choisir_meilleur(resultats),
        "modeles": resultats,
    }
    (dossier_modeles / NOM_OPTIMISATION).write_text(
        json.dumps(rapport, ensure_ascii=False, indent=2), encoding="utf-8")
    return ResultatOptimisation(rapport, meilleurs, predictions)


def tableau_resultats(rapport: dict[str, Any]) -> pd.DataFrame:
    """Une ligne par modèle : RMSE de validation croisée puis métriques de validation."""
    return pd.DataFrame({
        nom: {
            "rmse_cv": rapport["modeles"][nom]["rmse_cv_moyenne"],
            "rmse_cv_ecart_type": rapport["modeles"][nom]["rmse_cv_ecart_type"],
            **{f"validation_{m}": v for m, v in rapport["modeles"][nom]["validation"].items()},
        }
        for nom in rapport["choix"]["classement_rmse_cv"]
    }).T


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Optimise les hyperparamètres et choisit le modèle.")
    parser.add_argument("--random-state", type=int, default=RANDOM_STATE)
    args = parser.parse_args(arguments)
    rapport = executer_optimisation(random_state=args.random_state).rapport
    with pd.option_context("display.width", 220, "display.max_columns", None, "display.float_format", "{:.3f}".format):
        print(tableau_resultats(rapport))
    for nom in CANDIDATE_MODELS:
        print(f"{nom} : {rapport['modeles'][nom]['meilleurs_parametres']}")
    print("Modèle choisi :", rapport["choix"]["modele_choisi"], "| quasi égaux :", rapport["choix"]["quasi_egaux"])
    print(f"Durée : {rapport['parametres']['duree_totale_s']:.0f} s ; écrit : models/{NOM_OPTIMISATION}")


if __name__ == "__main__":
    main()
