"""Sélection des variables pertinentes.

Point d'entrée : ``python -m src.machine_learning.selection``, après le pipeline.
Écrit ``models/selection_variables.json``.

Quatre méthodes votent, **sur l'entraînement seul** :

- ``correlation`` : |r de Spearman| avec la cible ≥ 0,10 ;
- ``information_mutuelle`` : au-dessus du maximum obtenu en mélangeant la cible au hasard ;
- ``lasso`` : coefficient non nul d'un ``LassoCV`` ;
- ``permutation`` : mélanger la variable augmente la RMSE de la forêt aléatoire d'au moins
  0,05 point sur les plis écartés.

Une variable est gardée avec au moins ``VOTES_MINIMUM`` votes, **ou** si elle fait partie du
socle comportemental. Ce socle est un choix assumé : la problématique demande de mesurer
l'effet de l'étude, des réseaux sociaux et de la présence, même si cet effet est faible.
Le rapport dit pour chaque variable pourquoi elle est gardée.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.base import RegressorMixin
from sklearn.feature_selection import mutual_info_regression
from sklearn.linear_model import LassoCV

from src.exploratory_analysis.indicators import SEUIL_CORRELATION_MINIMALE
from src.machine_learning.registry import CANDIDATE_MODELS
from src.machine_learning.training import (
    RANDOM_STATE,
    ResultatComparaison,
    charger_donnees_preparees,
    construire_modeles,
    contraindre,
    entrainer_et_evaluer,
    plis_par_groupes,
)
from src.paths import project_root

NOM_SELECTION = "selection_variables.json"
METHODES = ("correlation", "information_mutuelle", "lasso", "permutation")
VOTES_MINIMUM = 3
SOCLE_COMPORTEMENTAL = ("heures_etude", "heures_reseaux", "presence")
SEUIL_PERMUTATION = 0.05
REPETITIONS = 10
REGLE_DECISION = (
    f"Variable gardée avec au moins {VOTES_MINIMUM} votes sur {len(METHODES)}, ou si elle appartient au socle "
    f"comportemental ({', '.join(SOCLE_COMPORTEMENTAL)}) exigé par la problématique."
)
CRITERE_CONFIRMATION = (
    "Sélection confirmée si, pour chaque modèle, la RMSE de validation croisée avec les variables gardées ne "
    "dépasse pas celle obtenue avec toutes les variables de plus d'un écart-type entre plis."
)


def score_correlation(X: pd.DataFrame, y: pd.Series) -> dict[str, float]:
    return X.corrwith(y, method="spearman").abs().fillna(0.0).to_dict()


def score_information_mutuelle(X: pd.DataFrame, y: pd.Series, random_state: int) -> tuple[dict[str, float], float]:
    """Information mutuelle et seuil de bruit (maximum sur 5 mélanges de la cible)."""
    def _mi(cible: np.ndarray) -> np.ndarray:
        return mutual_info_regression(X, cible, n_neighbors=10, random_state=random_state)

    rng = np.random.default_rng(random_state)
    seuil = float(max(_mi(rng.permutation(y.to_numpy())).max() for _ in range(5)))
    return dict(zip(X.columns, map(float, _mi(y.to_numpy())))), seuil


def score_lasso(X: pd.DataFrame, y: pd.Series, groupes: pd.Series, random_state: int) -> dict[str, float]:
    plis = list(plis_par_groupes(random_state=random_state).split(X, y, groupes))
    lasso = LassoCV(cv=plis, random_state=random_state).fit(X, y)
    return dict(zip(X.columns, np.abs(lasso.coef_).astype(float)))


def importance_permutation(
    modele: RegressorMixin, X: pd.DataFrame, y: pd.Series, groupes: pd.Series,
    repetitions: int = REPETITIONS, random_state: int = RANDOM_STATE,
) -> dict[str, float]:
    """Hausse moyenne de RMSE quand une variable est mélangée, mesurée sur les plis écartés."""
    rng = np.random.default_rng(random_state)
    hausses: dict[str, list[float]] = {c: [] for c in X.columns}
    for ajust, evalue in plis_par_groupes(random_state=random_state).split(X, y, groupes):
        ajuste = contraindre(modele, list(X.columns)).fit(X.iloc[ajust], y.iloc[ajust])
        X_eval, y_eval = X.iloc[evalue], y.iloc[evalue].to_numpy()

        def rmse(donnees: pd.DataFrame) -> float:
            return float(np.sqrt(np.mean((ajuste.predict(donnees) - y_eval) ** 2)))

        reference = rmse(X_eval)
        for colonne in X.columns:
            for _ in range(repetitions):
                melange = X_eval.copy()
                melange[colonne] = rng.permutation(X_eval[colonne].to_numpy())
                hausses[colonne].append(rmse(melange) - reference)
    return {c: float(np.mean(h)) for c, h in hausses.items()}


def selectionner_variables(
    X: pd.DataFrame, y: pd.Series, groupes: pd.Series,
    modeles: dict[str, RegressorMixin] | None = None, random_state: int = RANDOM_STATE,
    repetitions: int = REPETITIONS,
) -> dict[str, Any]:
    """Vote des quatre méthodes. Ne reçoit que l'entraînement."""
    modeles = modeles if modeles is not None else construire_modeles(random_state)
    mutuelle, seuil_mutuelle = score_information_mutuelle(X, y, random_state)
    scores = {
        "correlation": score_correlation(X, y),
        "information_mutuelle": mutuelle,
        "lasso": score_lasso(X, y, groupes, random_state),
        "permutation": importance_permutation(
            modeles["random_forest_regressor"], X, y, groupes, repetitions, random_state),
    }
    seuils = {"correlation": SEUIL_CORRELATION_MINIMALE, "information_mutuelle": seuil_mutuelle,
              "lasso": 1e-8, "permutation": SEUIL_PERMUTATION}
    tableau = []
    for variable in X.columns:
        ligne: dict[str, Any] = {"variable": variable}
        for methode in METHODES:
            ligne[f"{methode}_score"] = float(scores[methode][variable])
            ligne[f"{methode}_vote"] = bool(scores[methode][variable] > seuils[methode])
        ligne["votes"] = sum(ligne[f"{m}_vote"] for m in METHODES)
        par_vote, par_socle = ligne["votes"] >= VOTES_MINIMUM, variable in SOCLE_COMPORTEMENTAL
        ligne["retenue"] = par_vote or par_socle
        ligne["raison"] = "votes" if par_vote else "socle comportemental" if par_socle else "pas assez de votes"
        tableau.append(ligne)
    tableau.sort(key=lambda l: (-l["votes"], -l["permutation_score"]))
    return {
        "regle": REGLE_DECISION,
        "seuils": seuils,
        "tableau": tableau,
        "variables_retenues": [l["variable"] for l in tableau if l["retenue"]],
        "variables_ecartees": [l["variable"] for l in tableau if not l["retenue"]],
    }


@dataclass
class ResultatSelection:
    """Rapport écrit dans selection_variables.json et comparaisons avant / après."""

    rapport: dict[str, Any]
    avant: ResultatComparaison
    apres: ResultatComparaison


def executer_selection(
    dossier_prepare: Path | None = None, dossier_modeles: Path | None = None,
    random_state: int = RANDOM_STATE, modeles: dict[str, RegressorMixin] | None = None,
    repetitions: int = REPETITIONS,
) -> ResultatSelection:
    """Vote, compare les quatre modèles avant / après, écrit models/selection_variables.json."""
    donnees = charger_donnees_preparees(dossier_prepare)
    selection = selectionner_variables(
        donnees.X_entrainement, donnees.y_entrainement, donnees.groupes, modeles, random_state, repetitions)
    avant = entrainer_et_evaluer(donnees, modeles, random_state=random_state)
    apres = entrainer_et_evaluer(
        donnees.restreindre(selection["variables_retenues"]), modeles, random_state=random_state)
    verdicts = {}
    for nom in CANDIDATE_MODELS:
        cv_avant = avant.tableau["modeles"][nom]["validation_croisee"]
        cv_apres = apres.tableau["modeles"][nom]["validation_croisee"]
        verdicts[nom] = {
            "rmse_cv_avant": cv_avant["moyenne"]["rmse"],
            "rmse_cv_apres": cv_apres["moyenne"]["rmse"],
            "tolerance": cv_avant["ecart_type"]["rmse"],
            "accepte": cv_apres["moyenne"]["rmse"] <= cv_avant["moyenne"]["rmse"] + cv_avant["ecart_type"]["rmse"],
        }
    rapport = {
        **selection,
        "critere": CRITERE_CONFIRMATION,
        "verdicts": verdicts,
        "selection_confirmee": all(v["accepte"] for v in verdicts.values()),
        "random_state": random_state,
        "lignes_entrainement": len(donnees.X_entrainement),
    }
    dossier_modeles = dossier_modeles or project_root() / "models"
    dossier_modeles.mkdir(parents=True, exist_ok=True)
    (dossier_modeles / NOM_SELECTION).write_text(
        json.dumps(rapport, ensure_ascii=False, indent=2), encoding="utf-8")
    return ResultatSelection(rapport, avant, apres)


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Sélectionne les variables sur l'entraînement.")
    parser.add_argument("--random-state", type=int, default=RANDOM_STATE)
    args = parser.parse_args(arguments)
    rapport = executer_selection(random_state=args.random_state).rapport
    with pd.option_context("display.width", 220, "display.max_columns", None, "display.float_format", "{:.3f}".format):
        print(pd.DataFrame(rapport["tableau"]).set_index("variable"))
        print(pd.DataFrame(rapport["verdicts"]).T)
    print("Variables retenues :", rapport["variables_retenues"])
    print("Sélection confirmée :", rapport["selection_confirmee"], f"; écrit : models/{NOM_SELECTION}")


if __name__ == "__main__":
    main()
