"""Entraînement et comparaison des modèles de ``CANDIDATE_MODELS``.

Point d'entrée : ``python -m src.machine_learning.training``, après
``python -m src.data_processing.pipeline``. Écrit ``models/comparaison_modeles.json``.

Protocole
---------
1. Validation croisée à 5 plis sur l'entraînement, **par groupes** : deux étudiants aux
   notes identiques sont toujours dans le même pli.
2. Ajustement sur tout l'entraînement, puis mesure sur la validation. Elle ne sert qu'à
   mesurer : le classement suit la RMSE moyenne de validation croisée.
3. Référence : prédire toujours la moyenne. Un modèle utile doit faire mieux.
4. Contraintes de cohérence (``CONTRAINTES_MONOTONES``) sur les modèles à base d'arbres.
5. Étude d'ablation : mêmes modèles **sans la note du semestre précédent**, pour mesurer
   ce que les seules habitudes et le contexte permettent de prédire.
"""

from __future__ import annotations

import argparse
import json
import platform
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import sklearn
import xgboost
from sklearn.base import RegressorMixin, clone
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import GroupKFold
from sklearn.tree import DecisionTreeRegressor
from xgboost import XGBRegressor

from src.data_processing.contract import processed_directory
from src.data_processing.pipeline import CIBLE, COLONNE_NOTE_PRECEDENTE, COLONNES_EXPLICATIVES, RANDOM_STATE
from src.evaluation.metrics import agreger_metriques, calculer_metriques
from src.machine_learning.registry import CANDIDATE_MODELS, EVALUATION_METRICS
from src.paths import project_root

N_PLIS = 5
NOM_COMPARAISON = "comparaison_modeles.json"
NOM_REFERENCE_MOYENNE = "moyenne_constante"
# Toutes choses égales par ailleurs, étudier plus ne peut pas faire baisser le score prédit et passer
# plus de temps sur les réseaux sociaux ne peut pas le faire monter. Sans contrainte, l'effet de ces
# deux variables est si faible que la forêt apprenait du bruit dans le mauvais sens. Coût mesuré :
# environ 0,15 point de RMSE en validation croisée, moins que l'écart-type entre plis.
CONTRAINTES_MONOTONES = {"heures_etude": 1, "heures_reseaux": -1}
FICHIERS_PREPARES = ("X_train.csv", "y_train.csv", "groupes_train.csv", "X_validation.csv", "y_validation.csv")


def construire_modeles(random_state: int = RANDOM_STATE) -> dict[str, RegressorMixin]:
    """Les quatre modèles du cahier des charges, non ajustés, avec des réglages de départ.

    Les arbres sont volontairement peu profonds : environ 800 étudiants en entraînement.
    """
    modeles: dict[str, RegressorMixin] = {
        "linear_regression": LinearRegression(),
        "decision_tree_regressor": DecisionTreeRegressor(min_samples_leaf=20, random_state=random_state),
        "random_forest_regressor": RandomForestRegressor(
            n_estimators=300, min_samples_leaf=3, n_jobs=-1, random_state=random_state
        ),
        "xgboost_regressor": XGBRegressor(
            n_estimators=300, learning_rate=0.05, max_depth=3, subsample=0.8, colsample_bytree=0.8,
            tree_method="hist", n_jobs=-1, random_state=random_state,
        ),
    }
    return {nom: modeles[nom] for nom in CANDIDATE_MODELS}


def contraindre(modele: RegressorMixin, colonnes: list[str]) -> RegressorMixin:
    """Copie du modèle avec les contraintes des colonnes présentes (arbres seulement)."""
    copie = clone(modele)
    contraintes = [CONTRAINTES_MONOTONES.get(c, 0) for c in colonnes]
    for parametre, valeur in (("monotonic_cst", contraintes), ("monotone_constraints", tuple(contraintes))):
        if parametre in copie.get_params():
            copie.set_params(**{parametre: valeur})
    return copie


@dataclass(frozen=True)
class DonneesPreparees:
    """Jeux lus dans data/processed, et groupe de chaque ligne d'entraînement."""

    X_entrainement: pd.DataFrame
    y_entrainement: pd.Series
    groupes: pd.Series
    X_validation: pd.DataFrame
    y_validation: pd.Series

    def restreindre(self, colonnes: list[str]) -> DonneesPreparees:
        return DonneesPreparees(
            self.X_entrainement[colonnes], self.y_entrainement, self.groupes,
            self.X_validation[colonnes], self.y_validation,
        )


def charger_donnees_preparees(dossier: Path | None = None) -> DonneesPreparees:
    """Lit les jeux produits par le pipeline et vérifie leur cohérence."""
    dossier = dossier or processed_directory()
    absents = [nom for nom in FICHIERS_PREPARES if not (dossier / nom).is_file()]
    if absents:
        raise FileNotFoundError(
            f"Fichiers absents de {dossier} : {', '.join(absents)}. "
            "Lancer d'abord : python -m src.data_processing.pipeline"
        )
    X_ent, X_val = pd.read_csv(dossier / "X_train.csv"), pd.read_csv(dossier / "X_validation.csv")
    y_ent = pd.read_csv(dossier / "y_train.csv")[CIBLE]
    y_val = pd.read_csv(dossier / "y_validation.csv")[CIBLE]
    groupes = pd.read_csv(dossier / "groupes_train.csv")["groupe"]
    if list(X_ent.columns) != list(COLONNES_EXPLICATIVES) or list(X_val.columns) != list(COLONNES_EXPLICATIVES):
        raise ValueError("Colonnes préparées différentes de celles du pipeline : relancer le pipeline.")
    if not len(X_ent) == len(y_ent) == len(groupes) or len(X_val) != len(y_val):
        raise ValueError("Nombre de lignes différent entre variables, cible et groupes.")
    return DonneesPreparees(X_ent, y_ent, groupes, X_val, y_val)


def plis_par_groupes(n_plis: int = N_PLIS, random_state: int = RANDOM_STATE) -> GroupKFold:
    """Plis partagés par toutes les étapes : aucun groupe de notes n'est coupé en deux."""
    return GroupKFold(n_splits=n_plis, shuffle=True, random_state=random_state)


def evaluer_validation_croisee(
    modele: RegressorMixin, X: pd.DataFrame, y: pd.Series, groupes: pd.Series,
    n_plis: int = N_PLIS, random_state: int = RANDOM_STATE,
) -> dict[str, Any]:
    """Métriques de chaque pli, moyenne et écart-type. Le modèle reçu n'est pas modifié."""
    par_pli = []
    for ajust, evalue in plis_par_groupes(n_plis, random_state).split(X, y, groupes):
        copie = clone(modele).fit(X.iloc[ajust], y.iloc[ajust])
        par_pli.append(calculer_metriques(y.iloc[evalue], copie.predict(X.iloc[evalue])))
    return {**agreger_metriques(par_pli), "par_pli": par_pli}


@dataclass
class ResultatComparaison:
    """Tableau comparatif (sérialisable en JSON) et objets utiles à l'analyse."""

    tableau: dict[str, Any]
    modeles_ajustes: dict[str, RegressorMixin] = field(repr=False)
    predictions_validation: dict[str, np.ndarray] = field(repr=False)


def entrainer_et_evaluer(
    donnees: DonneesPreparees, modeles: dict[str, RegressorMixin] | None = None,
    n_plis: int = N_PLIS, random_state: int = RANDOM_STATE,
) -> ResultatComparaison:
    """Validation croisée, ajustement sur tout l'entraînement, puis mesure sur la validation."""
    modeles = modeles if modeles is not None else construire_modeles(random_state)
    X_ent, y_ent, X_val, y_val = (
        donnees.X_entrainement, donnees.y_entrainement, donnees.X_validation, donnees.y_validation)
    resultats: dict[str, Any] = {}
    ajustes: dict[str, RegressorMixin] = {}
    predictions: dict[str, np.ndarray] = {}

    def mesurer(modele: RegressorMixin) -> tuple[dict[str, Any], RegressorMixin, np.ndarray]:
        croisee = evaluer_validation_croisee(modele, X_ent, y_ent, donnees.groupes, n_plis, random_state)
        debut = time.perf_counter()
        ajuste = clone(modele).fit(X_ent, y_ent)
        duree = time.perf_counter() - debut
        prediction = np.asarray(ajuste.predict(X_val), dtype=float)
        return {
            "validation_croisee": croisee,
            "validation": calculer_metriques(y_val, prediction),
            "entrainement": calculer_metriques(y_ent, ajuste.predict(X_ent)),
            "temps_entrainement_s": duree,
        }, ajuste, prediction

    for nom, modele in modeles.items():
        resultats[nom], ajustes[nom], predictions[nom] = mesurer(contraindre(modele, list(X_ent.columns)))
    tableau = {
        "parametres": {
            "n_plis": n_plis,
            "random_state": random_state,
            "validation_croisee": "par groupes d'étudiants aux notes identiques",
            "critere_de_classement": "RMSE moyenne en validation croisée (la validation ne sert qu'à mesurer)",
            "metriques": list(EVALUATION_METRICS),
            "contraintes_monotones": CONTRAINTES_MONOTONES,
            "lignes": {"entrainement": len(X_ent), "validation": len(X_val)},
            "variables": list(X_ent.columns),
            "versions": {
                "python": platform.python_version(), "scikit_learn": sklearn.__version__,
                "xgboost": xgboost.__version__, "pandas": pd.__version__,
            },
        },
        "reference": {NOM_REFERENCE_MOYENNE: mesurer(DummyRegressor())[0]},
        "classement": sorted(resultats, key=lambda n: resultats[n]["validation_croisee"]["moyenne"]["rmse"]),
        "modeles": resultats,
    }
    return ResultatComparaison(tableau, ajustes, predictions)


def comparer_modeles(
    dossier_prepare: Path | None = None, dossier_modeles: Path | None = None,
    n_plis: int = N_PLIS, random_state: int = RANDOM_STATE, modeles: dict[str, RegressorMixin] | None = None,
) -> ResultatComparaison:
    """Compare les modèles avec puis sans la note précédente ; écrit models/comparaison_modeles.json."""
    donnees = charger_donnees_preparees(dossier_prepare)
    resultat = entrainer_et_evaluer(donnees, modeles, n_plis, random_state)
    sans_note = [c for c in donnees.X_entrainement.columns if c != COLONNE_NOTE_PRECEDENTE]
    ablation = entrainer_et_evaluer(donnees.restreindre(sans_note), modeles, n_plis, random_state).tableau
    resultat.tableau["sans_note_precedente"] = {
        "question": "Que peut-on prédire avec les seules habitudes et le contexte, sans l'ancienne note ?",
        "classement": ablation["classement"],
        "modeles": {
            nom: {"validation_croisee": r["validation_croisee"]["moyenne"], "validation": r["validation"]}
            for nom, r in ablation["modeles"].items()
        },
    }
    dossier_modeles = dossier_modeles or project_root() / "models"
    dossier_modeles.mkdir(parents=True, exist_ok=True)
    (dossier_modeles / NOM_COMPARAISON).write_text(
        json.dumps(resultat.tableau, ensure_ascii=False, indent=2), encoding="utf-8")
    return resultat


def tableau_resume(tableau: dict[str, Any]) -> pd.DataFrame:
    """Une ligne par modèle, dans l'ordre du classement, puis la référence."""
    sans_note = tableau.get("sans_note_precedente", {}).get("modeles", {})
    lignes = {}
    for nom, r in [*((n, tableau["modeles"][n]) for n in tableau["classement"]), *tableau["reference"].items()]:
        lignes[nom] = {
            "cv_rmse": r["validation_croisee"]["moyenne"]["rmse"],
            "cv_rmse_ecart_type": r["validation_croisee"]["ecart_type"]["rmse"],
            **{f"validation_{m}": r["validation"][m] for m in EVALUATION_METRICS},
            "entrainement_r2": r["entrainement"]["r2"],
            "r2_sans_note_precedente": sans_note[nom]["validation"]["r2"] if nom in sans_note else None,
        }
    return pd.DataFrame(lignes).T


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Compare les modèles candidats sur data/processed.")
    parser.add_argument("--n-plis", type=int, default=N_PLIS)
    parser.add_argument("--random-state", type=int, default=RANDOM_STATE)
    args = parser.parse_args(arguments)
    resultat = comparer_modeles(n_plis=args.n_plis, random_state=args.random_state)
    with pd.option_context("display.float_format", "{:.3f}".format, "display.width", 220, "display.max_columns", None):
        print(tableau_resume(resultat.tableau))
    print(f"Écrit : models/{NOM_COMPARAISON}")


if __name__ == "__main__":
    main()
