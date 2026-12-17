"""Explicabilité SHAP du modèle final : importance globale et explication individuelle.

Point d'entrée : ``python -m src.explainability.shap_explainer``, après
``python -m src.machine_learning.model_store``.

- Modèle à base d'arbres (arbre, forêt, XGBoost) : ``shap.TreeExplainer``, exact.
- Régression linéaire : ``shap.LinearExplainer``, avec l'entraînement comme référence.

Dans les deux cas, valeur de base + somme des contributions = prédiction du modèle. Cette
égalité est vérifiée à la construction et à chaque explication (``ErreurAdditivite`` sinon).

Fichiers écrits dans ``models/`` : ``shap_reference.json`` (valeur de base, moyennes,
libellés, empreinte du modèle) et ``shap_importance_globale.json``.

SHAP décrit le comportement du modèle. Il ne mesure pas l'effet réel d'une habitude. Le sens de
l'étude et des réseaux sociaux est imposé par ``CONTRAINTES_MONOTONES`` (training.py) : SHAP en
mesure seulement la taille.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline

from src.data_processing.pipeline import RANDOM_STATE, lire_jeu, preparer
from src.evaluation.metrics import calculer_metriques
from src.machine_learning.model_store import (
    NOM_MODELE_FICHIER,
    SCORE_MAXIMUM,
    SCORE_MINIMUM,
    TOLERANCE_COHERENCE_RMSE,
    ModeleIncompatible,
    _borner,
    _dossier_modeles,
    _lire_json,
    _modele_en_cache,
    charger_metadonnees,
    charger_modele,
    valider_saisie,
)

NOM_REFERENCE = "shap_reference.json"
NOM_IMPORTANCE = "shap_importance_globale.json"
# En points de score. XGBoost calcule en simple précision : 1e-2 reste invisible au centième affiché.
TOLERANCE_ADDITIVITE = 1e-2
# |corrélation de Spearman| entre une variable et ses contributions, à partir de laquelle on parle d'un sens.
SEUIL_SENS = 0.5

LIBELLES: dict[str, dict[str, str]] = {
    "heures_etude": {"libelle": "Heures d'étude par jour", "unite": "h"},
    "sessions_etude": {"libelle": "Sessions d'étude par jour", "unite": ""},
    "heures_reseaux": {"libelle": "Réseaux sociaux par jour", "unite": "h"},
    "heures_competences": {"libelle": "Développement de compétences par jour", "unite": "h"},
    "activites": {"libelle": "Activités parascolaires", "unite": ""},
    "en_ligne": {"libelle": "Préférence pour les cours en ligne", "unite": ""},
    "presence": {"libelle": "Présence en cours", "unite": "%"},
    "suivi_enseignant": {"libelle": "Suivi avec un enseignant", "unite": ""},
    "semestre": {"libelle": "Semestre en cours", "unite": ""},
    "credits": {"libelle": "Crédits validés", "unite": ""},
    "sgpa_precedent": {"libelle": "Moyenne du semestre précédent", "unite": "/4"},
    "age": {"libelle": "Âge", "unite": "ans"},
    "anglais": {"libelle": "Niveau d'anglais", "unite": ""},
    "ordinateur": {"libelle": "Ordinateur personnel", "unite": ""},
}
MODALITES: dict[str, dict[int, str]] = {"anglais": {0: "débutant", 1: "intermédiaire", 2: "avancé"}}

AVERTISSEMENT = (
    "Ces contributions décrivent le calcul du modèle, appris sur une enquête auprès d'étudiants. Elles ne "
    "prouvent pas qu'une habitude cause un meilleur ou un moins bon résultat. Pour les heures d'étude et les "
    "réseaux sociaux, dont l'effet est très faible, le sens est fixé à l'entraînement."
)


class ErreurAdditivite(RuntimeError):
    """La valeur de base plus les contributions ne redonnent pas la prédiction du modèle."""


# --- Calcul SHAP ------------------------------------------------------------------------


def _transformer(modele: Pipeline, X: pd.DataFrame) -> pd.DataFrame:
    """Valeurs telles que le modèle les reçoit (sortie du préprocesseur)."""
    return modele.named_steps["preprocesseur"].transform(X)


def construire_explainer(modele: Pipeline, X_reference: pd.DataFrame | None = None) -> Any:
    """Explainer adapté au modèle. ``X_reference`` (valeurs brutes) ne sert qu'à la régression linéaire."""
    import shap

    estimateur = modele.named_steps["modele"]
    if hasattr(estimateur, "coef_"):
        if X_reference is None:
            raise ValueError("La régression linéaire a besoin des données de référence.")
        masqueur = shap.maskers.Independent(_transformer(modele, X_reference), max_samples=len(X_reference))
        return shap.LinearExplainer(estimateur, masqueur)
    return shap.TreeExplainer(estimateur)


def valeurs_shap(explainer: Any, modele: Pipeline, X: pd.DataFrame) -> tuple[np.ndarray, float]:
    """Contributions (lignes × variables) et valeur de base, après contrôle de l'additivité."""
    transforme = _transformer(modele, X)
    valeurs = np.asarray(explainer.shap_values(transforme), dtype=float).reshape(len(X), -1)
    base = float(np.ravel(explainer.expected_value)[0])
    ecart = float(np.max(np.abs(base + valeurs.sum(axis=1) - np.asarray(modele.predict(X), dtype=float))))
    if not ecart <= TOLERANCE_ADDITIVITE:
        raise ErreurAdditivite(f"Valeur de base + contributions différentes de la prédiction (écart {ecart:.3g}).")
    return valeurs, base


# --- Construction -----------------------------------------------------------------------


@dataclass
class ResultatExplicabilite:
    """Contenu des deux fichiers JSON et objets utiles au notebook."""

    reference: dict[str, Any]
    importance: dict[str, Any]
    X_validation: pd.DataFrame
    valeurs_validation: np.ndarray


def _sens(valeurs: pd.Series, contributions: np.ndarray) -> str:
    """Tendance entre la valeur d'une variable et sa contribution, sans la forcer si elle n'est pas nette."""
    r = valeurs.reset_index(drop=True).corr(pd.Series(contributions), method="spearman")
    if pd.isna(r) or abs(r) < SEUIL_SENS:
        return "effet variable selon les étudiants"
    return "tend à augmenter le score quand elle augmente" if r > 0 else "tend à diminuer le score quand elle augmente"


def construire(
    dossier_brut: Path | None = None, dossier_modeles: Path | None = None, random_state: int = RANDOM_STATE
) -> ResultatExplicabilite:
    """Explique le modèle sauvegardé sur la validation. N'écrit rien."""
    import shap

    dossier = _dossier_modeles(dossier_modeles)
    modele, metadonnees = charger_modele(dossier), charger_metadonnees(dossier)
    if random_state != metadonnees["random_state"]:
        raise ValueError("random_state différent de celui du modèle final.")
    variables = [v["nom"] for v in metadonnees["variables"]]
    jeux = preparer(lire_jeu(dossier_brut), random_state=random_state)
    X_ent, X_val = jeux.X_entrainement_brut[variables], jeux.X_validation_brut[variables]
    rmse = calculer_metriques(jeux.y_validation, modele.predict(X_val))["rmse"]
    if abs(rmse - metadonnees["metriques_validation"]["rmse"]) > TOLERANCE_COHERENCE_RMSE:
        raise ValueError("Données ou modèle modifiés : relancer python -m src.machine_learning.model_store.")

    explainer = construire_explainer(modele, X_ent)
    valeurs, base = valeurs_shap(explainer, modele, X_val)
    commun = {
        "fichier_modele": {"nom": NOM_MODELE_FICHIER, "sha256": metadonnees["fichier_modele"]["sha256"]},
        "versions": {"shap": shap.__version__},
        "date_creation": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "avertissement": AVERTISSEMENT,
    }
    reference = {
        "methode": type(explainer).__name__,
        "variables": variables,
        "valeur_de_base": base,
        "moyennes_reference": {v["nom"]: v["moyenne_entrainement"] for v in metadonnees["variables"]},
        "libelles": {v: LIBELLES[v] for v in variables},
        **commun,
    }
    if hasattr(modele.named_steps["modele"], "coef_"):
        # L'API n'a pas les données d'entraînement : de quoi refaire le calcul linéaire exact.
        reference["moyennes_transformees"] = _transformer(modele, X_ent).mean().tolist()

    moyennes_abs = np.abs(valeurs).mean(axis=0)
    total = float(moyennes_abs.sum())
    importance = {
        "methode": "moyenne des |valeurs SHAP| sur la validation",
        "unite": "points de score de productivité",
        "lignes": len(X_val),
        "valeur_de_base": base,
        "variables": [
            {
                "rang": rang,
                "variable": variables[j],
                "libelle": LIBELLES[variables[j]]["libelle"],
                "importance_moyenne_abs": float(moyennes_abs[j]),
                "part_pourcent": 100.0 * float(moyennes_abs[j]) / total if total else 0.0,
                "sens": _sens(X_val[variables[j]], valeurs[:, j]),
            }
            for rang, j in enumerate(np.argsort(-moyennes_abs, kind="stable"), start=1)
        ],
        **commun,
    }
    return ResultatExplicabilite(reference, importance, X_val, valeurs)


def sauvegarder(resultat: ResultatExplicabilite, dossier_modeles: Path | None = None) -> None:
    dossier = _dossier_modeles(dossier_modeles)
    for nom, contenu in ((NOM_REFERENCE, resultat.reference), (NOM_IMPORTANCE, resultat.importance)):
        (dossier / nom).write_text(
            json.dumps(contenu, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")


def executer(
    dossier_brut: Path | None = None, dossier_modeles: Path | None = None, random_state: int = RANDOM_STATE
) -> ResultatExplicabilite:
    """Construit, sauvegarde, puis contrôle une explication relue depuis les fichiers."""
    resultat = construire(dossier_brut, dossier_modeles, random_state)
    sauvegarder(resultat, dossier_modeles)
    expliquer_un_etudiant(charger_metadonnees(dossier_modeles)["exemple_de_controle"]["saisie"], dossier_modeles)
    return resultat


# --- Explication individuelle (API) -------------------------------------------------------


def charger_reference(dossier_modeles: Path | None = None, metadonnees: dict[str, Any] | None = None) -> dict[str, Any]:
    """Relit ``shap_reference.json`` et vérifie qu'il correspond au modèle sauvegardé."""
    dossier = _dossier_modeles(dossier_modeles)
    reference = _lire_json(dossier / NOM_REFERENCE, "python -m src.explainability.shap_explainer")
    metadonnees = metadonnees if metadonnees is not None else charger_metadonnees(dossier)
    if (
        reference["fichier_modele"]["sha256"] != metadonnees["fichier_modele"]["sha256"]
        or reference["variables"] != [v["nom"] for v in metadonnees["variables"]]
    ):
        raise ModeleIncompatible(
            f"{NOM_REFERENCE} ne correspond pas au modèle sauvegardé : "
            "relancer python -m src.explainability.shap_explainer"
        )
    return reference


# Un explainer par modèle chargé : le construire à chaque requête serait lent.
_EXPLAINERS: dict[str, Any] = {}


def _contributions(modele: Pipeline, reference: dict[str, Any], ligne: pd.DataFrame) -> tuple[np.ndarray, float]:
    estimateur = modele.named_steps["modele"]
    if hasattr(estimateur, "coef_"):
        ecarts = _transformer(modele, ligne).to_numpy(dtype=float)[0] - np.array(reference["moyennes_transformees"])
        valeurs, base = np.asarray(estimateur.coef_, dtype=float) * ecarts, float(reference["valeur_de_base"])
        if abs(base + valeurs.sum() - float(modele.predict(ligne)[0])) > TOLERANCE_ADDITIVITE:
            raise ErreurAdditivite("Explication linéaire différente de la prédiction.")
        return valeurs, base
    cle = reference["fichier_modele"]["sha256"]
    if cle not in _EXPLAINERS:
        _EXPLAINERS.clear()
        _EXPLAINERS[cle] = construire_explainer(modele)
    valeurs, base = valeurs_shap(_EXPLAINERS[cle], modele, ligne)
    return valeurs[0], base


def _nombre_fr(valeur: float, decimales: int = 2) -> str:
    texte = f"{valeur:.{decimales}f}".rstrip("0").rstrip(".")
    return (texte if texte not in ("-0", "") else "0").replace(".", ",")


def afficher_valeur(variable: str, valeur: float, unite: str) -> str:
    """Valeur lisible : « intermédiaire » pour l'anglais, « 3,2/4 » pour une note, « 2 h » pour une durée."""
    modalites = MODALITES.get(variable)
    if modalites:
        return modalites[min(modalites, key=lambda code: abs(code - valeur))]
    return f"{_nombre_fr(valeur)}{unite}" if unite.startswith("/") else f"{_nombre_fr(valeur)} {unite}".rstrip()


def _phrase(variable: str, libelle: str, unite: str, valeur: float, moyenne: float, contribution: float) -> str:
    debut = f"{libelle} : {afficher_valeur(variable, valeur, unite)}"
    if variable not in MODALITES:
        debut += f" (moyenne de l'enquête : {afficher_valeur(variable, moyenne, unite)})"
    points = _nombre_fr(abs(contribution))
    if points == "0":
        return f"{debut} ; presque sans effet sur ce score."
    verbe = "fait monter" if contribution > 0 else "fait baisser"
    return f"{debut} ; {verbe} le score de {points} point{'s' if abs(contribution) >= 2 else ''}."


def expliquer_un_etudiant(saisie: dict[str, Any], dossier_modeles: Path | None = None) -> dict[str, Any]:
    """Explication SHAP d'une prédiction, sérialisable en JSON, contributions triées par effet absolu."""
    modele, metadonnees = _modele_en_cache(dossier_modeles)
    reference = charger_reference(dossier_modeles, metadonnees)
    valeurs = valider_saisie(saisie, metadonnees)
    variables = reference["variables"]
    ligne = pd.DataFrame([valeurs], columns=variables)
    contributions, base = _contributions(modele, reference, ligne)
    brut = float(modele.predict(ligne)[0])
    score, borne = _borner(brut), not SCORE_MINIMUM <= brut <= SCORE_MAXIMUM
    details = []
    for j in sorted(range(len(variables)), key=lambda k: (-abs(contributions[k]), k)):
        v, c = variables[j], float(contributions[j])
        libelle, moyenne = reference["libelles"][v], float(reference["moyennes_reference"][v])
        details.append({
            "variable": v,
            "libelle": libelle["libelle"],
            "unite": libelle["unite"],
            "valeur_saisie": float(valeurs[v]),
            "moyenne_reference": moyenne,
            "contribution": c,
            "sens": "augmente" if c > 0 else "diminue" if c < 0 else "neutre",
            "explication": _phrase(v, libelle["libelle"], libelle["unite"], float(valeurs[v]), moyenne, c),
        })
    return {
        "valeur_de_base": base,
        "score_predit": score,
        "score_brut": brut,
        "somme_contributions": float(np.sum(contributions)),
        "score_borne": borne,
        "bornage": {
            "applique": borne,
            "message": (
                f"Le modèle donne {_nombre_fr(brut)}, hors de l'échelle 0 à 100 : score ramené à {_nombre_fr(score)}."
                if borne else None
            ),
        },
        "unite": "points de score de productivité",
        "contributions": details,
        "avertissement": AVERTISSEMENT,
    }


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Explicabilité SHAP du modèle final EduSmart.")
    parser.add_argument("--random-state", type=int, default=RANDOM_STATE)
    args = parser.parse_args(arguments)
    resultat = executer(random_state=args.random_state)
    print(f"{resultat.reference['methode']} ; valeur de base = {resultat.reference['valeur_de_base']:.2f}")
    print(f"Importance globale sur {resultat.importance['lignes']} étudiants de validation :")
    for v in resultat.importance["variables"]:
        print(f"  {v['rang']}. {v['variable']:<16} {v['importance_moyenne_abs']:6.2f} pts "
              f"({v['part_pourcent']:4.1f} %) {v['sens']}")
    print(f"Écrit : models/{NOM_REFERENCE}, models/{NOM_IMPORTANCE}")


if __name__ == "__main__":
    main()
