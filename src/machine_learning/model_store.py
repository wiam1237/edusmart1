"""Modèle final : construction, sauvegarde, chargement et prédiction individuelle.

Point d'entrée : ``python -m src.machine_learning.model_store``, après la sélection et
l'optimisation. Le module relit leurs décisions : variables retenues
(``selection_variables.json``), modèle et réglages choisis
(``optimisation_hyperparametres.json``). Rien n'est écrit en dur.

Un seul ``Pipeline`` scikit-learn (préprocesseur puis modèle) reçoit les valeurs brutes du
formulaire. Il est ajusté sur la partie entraînement, puis mesuré une fois sur la validation :
la RMSE doit être celle de l'optimisation, sinon rien n'est sauvegardé.

Fichiers écrits dans ``models/`` : ``modele_final.joblib`` et ``modele_final.json``.
L'API recharge le modèle avec ``charger_modele()`` et prédit avec ``predire_un_etudiant()``.
Une saisie invalide lève ``SaisieInvalide``, avec un message par champ.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import numbers
import platform
from dataclasses import dataclass
from datetime import datetime, timezone
from importlib import metadata as importlib_metadata
from pathlib import Path
from typing import Any, Mapping

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.base import RegressorMixin
from sklearn.pipeline import Pipeline

from src.data_processing.pipeline import (
    BORNES_VALIDES,
    CIBLE,
    COLONNES_ENTIERES,
    COLONNES_EXPLICATIVES,
    RANDOM_STATE,
    TAILLE_VALIDATION,
    construire_preprocesseur,
    lire_jeu,
    preparer,
)
from src.evaluation.metrics import calculer_metriques
from src.paths import project_root

NOM_MODELE_FICHIER = "modele_final.joblib"
NOM_METADONNEES = "modele_final.json"

SCORE_MINIMUM = 0.0
SCORE_MAXIMUM = 100.0
DECIMALES = 2
# Même modèle, mêmes lignes : seuls des arrondis peuvent séparer la RMSE de celle de l'optimisation.
TOLERANCE_COHERENCE_RMSE = 1e-3


class SaisieInvalide(ValueError):
    """Saisie du formulaire refusée. ``erreurs`` associe un message à chaque champ en cause."""

    def __init__(self, erreurs: dict[str, str]) -> None:
        self.erreurs = dict(erreurs)
        super().__init__("Saisie invalide : " + " ; ".join(f"{c} : {m}" for c, m in self.erreurs.items()))


class ModeleIncompatible(RuntimeError):
    """Le fichier du modèle ne peut pas être rechargé sans risque (version ou contenu différents)."""


def _dossier_modeles(dossier_modeles: Path | None) -> Path:
    return Path(dossier_modeles) if dossier_modeles is not None else project_root() / "models"


def _lire_json(chemin: Path, commande: str) -> dict[str, Any]:
    if not chemin.is_file():
        raise FileNotFoundError(f"{chemin} absent. Lancer d'abord : {commande}")
    return json.loads(chemin.read_text(encoding="utf-8"))


# --- Décisions des étapes précédentes --------------------------------------------------


def lire_variables_retenues(dossier_modeles: Path | None = None) -> list[str]:
    """Variables retenues par la sélection, dans l'ordre de son rapport."""
    selection = _lire_json(
        _dossier_modeles(dossier_modeles) / "selection_variables.json", "python -m src.machine_learning.selection")
    if not selection.get("selection_confirmee"):
        raise ValueError("La sélection des variables n'est pas confirmée : modèle final non construit.")
    variables = list(selection["variables_retenues"])
    inconnues = [v for v in variables if v not in COLONNES_EXPLICATIVES]
    if inconnues or not variables:
        raise ValueError(f"Variables retenues inutilisables : {inconnues or 'liste vide'}")
    return variables


def lire_optimisation(dossier_modeles: Path | None = None) -> dict[str, Any]:
    """Rapport de l'optimisation : modèle choisi, réglages et métriques."""
    return _lire_json(
        _dossier_modeles(dossier_modeles) / "optimisation_hyperparametres.json",
        "python -m src.machine_learning.tuning")


def construire_estimateur(nom: str, parametres: dict[str, Any], random_state: int = RANDOM_STATE) -> RegressorMixin:
    """Le modèle choisi avec ses meilleurs réglages (xgboost importé seulement s'il est choisi)."""
    if nom == "linear_regression":
        from sklearn.linear_model import LinearRegression

        return LinearRegression(**parametres)
    if nom == "decision_tree_regressor":
        from sklearn.tree import DecisionTreeRegressor

        return DecisionTreeRegressor(random_state=random_state, **parametres)
    if nom == "random_forest_regressor":
        from sklearn.ensemble import RandomForestRegressor

        return RandomForestRegressor(n_estimators=300, n_jobs=1, random_state=random_state, **parametres)
    if nom == "xgboost_regressor":
        from xgboost import XGBRegressor

        return XGBRegressor(tree_method="hist", n_jobs=1, random_state=random_state, **parametres)
    raise ValueError(f"Modèle inconnu : {nom}")


# --- Construction ---------------------------------------------------------------------


@dataclass
class ResultatModeleFinal:
    """Pipeline ajusté, métadonnées à sauvegarder et mesures sur la validation."""

    modele: Pipeline
    metadonnees: dict[str, Any]
    X_validation: pd.DataFrame
    y_validation: pd.Series
    predictions_validation: np.ndarray


def _version(paquet: str) -> str | None:
    try:
        return importlib_metadata.version(paquet)
    except importlib_metadata.PackageNotFoundError:
        return None


def _borner(prediction: float) -> float:
    return round(float(min(max(prediction, SCORE_MINIMUM), SCORE_MAXIMUM)), DECIMALES)


def construire_et_evaluer(
    dossier_brut: Path | None = None, dossier_modeles: Path | None = None, random_state: int = RANDOM_STATE
) -> ResultatModeleFinal:
    """Ajuste le pipeline final sur l'entraînement et le mesure sur la validation. N'écrit rien."""
    variables = lire_variables_retenues(dossier_modeles)
    optimisation = lire_optimisation(dossier_modeles)
    if optimisation["parametres"]["variables"] != variables:
        raise ValueError("L'optimisation n'a pas utilisé les variables retenues : relancer la sélection puis l'optimisation.")
    nom = optimisation["choix"]["modele_choisi"]
    parametres = optimisation["modeles"][nom]["meilleurs_parametres"]

    from src.machine_learning.training import CONTRAINTES_MONOTONES, contraindre  # importe xgboost, inutile à l'API

    jeux = preparer(lire_jeu(dossier_brut), random_state=random_state)
    X_ent, y_ent = jeux.X_entrainement_brut[variables], jeux.y_entrainement
    X_val, y_val = jeux.X_validation_brut[variables], jeux.y_validation
    modele = Pipeline([
        ("preprocesseur", construire_preprocesseur(True, variables)),
        ("modele", contraindre(construire_estimateur(nom, parametres, random_state), variables)),
    ]).fit(X_ent, y_ent)
    predictions = np.asarray(modele.predict(X_val), dtype=float)
    metriques = calculer_metriques(y_val, predictions)
    rmse_attendue = optimisation["modeles"][nom]["validation"]["rmse"]
    if abs(metriques["rmse"] - rmse_attendue) > TOLERANCE_COHERENCE_RMSE:
        raise ValueError(
            f"RMSE de validation {metriques['rmse']:.4f} différente de celle de l'optimisation ({rmse_attendue:.4f}) : "
            "relancer toutes les étapes depuis le pipeline."
        )

    exemple = {v: float(X_val.iloc[0][v]) for v in variables}
    prediction_exemple = float(modele.predict(pd.DataFrame([exemple], columns=variables))[0])
    metadonnees: dict[str, Any] = {
        "nom_modele": nom,
        "hyperparametres": parametres,
        "contraintes_monotones": {v: s for v, s in CONTRAINTES_MONOTONES.items() if v in variables},
        "variables": [
            {
                "nom": v,
                "entier": v in COLONNES_ENTIERES,
                "bornes_observees_entrainement": {"min": float(X_ent[v].min()), "max": float(X_ent[v].max())},
                "bornes_valides": {"min": float(BORNES_VALIDES[v][0]), "max": float(BORNES_VALIDES[v][1])},
                "mediane_entrainement": float(X_ent[v].median()),
                "moyenne_entrainement": float(X_ent[v].mean()),
            }
            for v in variables
        ],
        "metriques_validation": metriques,
        "validation_croisee": {
            "rmse_moyenne": optimisation["modeles"][nom]["rmse_cv_moyenne"],
            "rmse_ecart_type": optimisation["modeles"][nom]["rmse_cv_ecart_type"],
        },
        "exemple_de_controle": {
            "source": "première ligne de la validation",
            "saisie": exemple,
            "score_reel": float(y_val.iloc[0]),
            "score": _borner(prediction_exemple),
        },
        "sortie": {"cible": CIBLE, "minimum": SCORE_MINIMUM, "maximum": SCORE_MAXIMUM, "decimales": DECIMALES},
        "separation": {
            "taille_validation": TAILLE_VALIDATION, "lignes_entrainement": len(X_ent), "lignes_validation": len(X_val)},
        "random_state": random_state,
        "versions": {
            "python": platform.python_version(),
            "scikit-learn": sklearn.__version__,
            "xgboost": _version("xgboost"),
            "pandas": pd.__version__,
            "numpy": np.__version__,
        },
        "date_entrainement": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "limites": jeux.rapport["limites"],
    }
    return ResultatModeleFinal(modele, metadonnees, X_val, y_val, predictions)


# --- Sauvegarde et chargement --------------------------------------------------------------


def _empreinte(chemin: Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


def sauvegarder(resultat: ResultatModeleFinal, dossier_modeles: Path | None = None) -> dict[str, Path]:
    """Écrit le pipeline (joblib) et ses métadonnées (JSON, avec l'empreinte SHA-256 du joblib)."""
    dossier = _dossier_modeles(dossier_modeles)
    dossier.mkdir(parents=True, exist_ok=True)
    chemin_modele, chemin_meta = dossier / NOM_MODELE_FICHIER, dossier / NOM_METADONNEES
    joblib.dump(resultat.modele, chemin_modele)
    resultat.metadonnees["fichier_modele"] = {"nom": NOM_MODELE_FICHIER, "sha256": _empreinte(chemin_modele)}
    chemin_meta.write_text(json.dumps(resultat.metadonnees, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"modele": chemin_modele, "metadonnees": chemin_meta}


def charger_metadonnees(dossier_modeles: Path | None = None) -> dict[str, Any]:
    """Relit models/modele_final.json (variables, bornes, métriques, versions, empreinte)."""
    return _lire_json(_dossier_modeles(dossier_modeles) / NOM_METADONNEES, "python -m src.machine_learning.model_store")


def charger_modele(dossier_modeles: Path | None = None) -> Pipeline:
    """Recharge le pipeline final après contrôle de la version de scikit-learn et du fichier.

    Lève ``ModeleIncompatible`` si scikit-learn n'a pas la version des métadonnées
    (un pipeline rechargé avec une autre version peut échouer ou prédire autrement),
    si le fichier ne correspond pas à son empreinte, ou si les variables attendues
    par le modèle diffèrent de celles des métadonnées.
    """
    dossier = _dossier_modeles(dossier_modeles)
    metadonnees = charger_metadonnees(dossier)
    chemin = dossier / NOM_MODELE_FICHIER
    if not chemin.is_file():
        raise FileNotFoundError(f"{chemin} absent. Lancer d'abord : python -m src.machine_learning.model_store")

    version_entrainement = metadonnees["versions"]["scikit-learn"]
    if version_entrainement != sklearn.__version__:
        raise ModeleIncompatible(
            f"Le modèle a été entraîné avec scikit-learn {version_entrainement}, mais la version installée "
            f"est {sklearn.__version__}. Installer scikit-learn=={version_entrainement} ou réentraîner le "
            "modèle : python -m src.machine_learning.model_store"
        )
    if _empreinte(chemin) != metadonnees["fichier_modele"]["sha256"]:
        raise ModeleIncompatible(
            f"{chemin.name} ne correspond pas à {NOM_METADONNEES} (empreinte SHA-256 différente) : "
            "les deux fichiers doivent venir de la même exécution."
        )
    modele = joblib.load(chemin)
    attendues = [v["nom"] for v in metadonnees["variables"]]
    if not isinstance(modele, Pipeline) or list(getattr(modele, "feature_names_in_", [])) != attendues:
        raise ModeleIncompatible(f"Le modèle rechargé n'attend pas les variables {attendues}.")
    return modele


# Cache : l'API recharge le modèle seulement si l'un des deux fichiers a changé.
_CACHE: dict[str, tuple[tuple[int, int], Pipeline, dict[str, Any]]] = {}


def _modele_en_cache(dossier_modeles: Path | None) -> tuple[Pipeline, dict[str, Any]]:
    dossier = _dossier_modeles(dossier_modeles).resolve()
    chemin_modele, chemin_meta = dossier / NOM_MODELE_FICHIER, dossier / NOM_METADONNEES
    if not chemin_modele.is_file() or not chemin_meta.is_file():
        raise FileNotFoundError(f"Modèle final absent de {dossier}. Lancer : python -m src.machine_learning.model_store")
    signature = (chemin_modele.stat().st_mtime_ns, chemin_meta.stat().st_mtime_ns)
    cle = str(dossier)
    if cle not in _CACHE or _CACHE[cle][0] != signature:
        _CACHE[cle] = (signature, charger_modele(dossier), charger_metadonnees(dossier))
    return _CACHE[cle][1], _CACHE[cle][2]


# --- Prédiction individuelle ----------------------------------------------------------------


def valider_saisie(saisie: Any, metadonnees: Mapping[str, Any]) -> dict[str, float]:
    """Contrôle la saisie et renvoie les valeurs dans l'ordre des variables du modèle.

    Refuse : un champ manquant, un champ inconnu, une valeur non numérique (texte,
    booléen, None), non finie ou hors des bornes valides (bornes incluses).
    Tous les problèmes sont rapportés ensemble.
    """
    if not isinstance(saisie, Mapping):
        raise SaisieInvalide({"saisie": "un dictionnaire champ -> valeur est attendu"})
    variables = {v["nom"]: v for v in metadonnees["variables"]}
    erreurs: dict[str, str] = {}
    for champ in saisie:
        if champ not in variables:
            erreurs[str(champ)] = f"champ inconnu (champs attendus : {', '.join(variables)})"
    valeurs: dict[str, float] = {}
    for nom, description in variables.items():
        if nom not in saisie:
            erreurs[nom] = "champ manquant"
            continue
        valeur = saisie[nom]
        if isinstance(valeur, (bool, np.bool_)) or not isinstance(valeur, numbers.Real):
            erreurs[nom] = f"valeur numérique attendue, reçu {type(valeur).__name__}"
            continue
        valeur = float(valeur)
        if not math.isfinite(valeur):
            erreurs[nom] = "valeur finie attendue"
            continue
        minimum, maximum = description["bornes_valides"]["min"], description["bornes_valides"]["max"]
        if (minimum is not None and valeur < minimum) or (maximum is not None and valeur > maximum):
            erreurs[nom] = f"{valeur:g} hors des bornes [{minimum:g} ; {maximum:g}]"
            continue
        valeurs[nom] = valeur
    if erreurs:
        raise SaisieInvalide(erreurs)
    return valeurs


def predire_un_etudiant(saisie: dict[str, Any], dossier_modeles: Path | None = None) -> float:
    """Score de productivité prédit pour un étudiant, borné à [0 ; 100] et arrondi au centième.

    ``saisie`` contient exactement les variables du modèle (voir ``modele_final.json``).
    Lève ``SaisieInvalide`` si elle est incomplète, contient un champ inconnu ou une
    valeur non numérique ou hors bornes.
    """
    modele, metadonnees = _modele_en_cache(dossier_modeles)
    valeurs = valider_saisie(saisie, metadonnees)
    ligne = pd.DataFrame([valeurs], columns=[v["nom"] for v in metadonnees["variables"]])
    return _borner(modele.predict(ligne)[0])


# --- Exécution complète -----------------------------------------------------------------------


def executer(
    dossier_brut: Path | None = None,
    dossier_modeles: Path | None = None,
    random_state: int = RANDOM_STATE,
) -> ResultatModeleFinal:
    """Construit, évalue, sauvegarde, puis vérifie que le modèle rechargé prédit à l'identique."""
    resultat = construire_et_evaluer(dossier_brut, dossier_modeles, random_state)
    sauvegarder(resultat, dossier_modeles)
    recharge = charger_modele(dossier_modeles)
    if not np.array_equal(recharge.predict(resultat.X_validation), resultat.predictions_validation):
        raise ModeleIncompatible("Le modèle rechargé ne redonne pas exactement les mêmes prédictions.")
    return resultat


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Construit et sauvegarde le modèle final EduSmart.")
    parser.add_argument("--random-state", type=int, default=RANDOM_STATE)
    args = parser.parse_args(arguments)
    resultat = executer(random_state=args.random_state)
    meta = resultat.metadonnees
    print(f"Modèle : {meta['nom_modele']} {meta['hyperparametres']}")
    print("Variables :", [v["nom"] for v in meta["variables"]])
    print("Validation :", {k: round(v, 3) for k, v in meta["metriques_validation"].items() if v is not None})
    print(f"Écrit : models/{NOM_MODELE_FICHIER}, models/{NOM_METADONNEES}")


if __name__ == "__main__":
    main()
