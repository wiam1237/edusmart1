"""Tableau de bord : indicateurs de l'enquête, importance SHAP globale et statistiques personnelles.

Trois sources, jamais mélangées :

- **Enquête** (``indicateurs_reference``, ``importance_shap_globale``) : le jeu nettoyé par le
  pipeline (``data/processed/jeu_nettoye.csv``). Calculé une fois au démarrage. Si le fichier
  manque, l'API démarre quand même et la route répond 503 avec la commande à lancer.
- **Plateforme** (``habitudes_plateforme``) : sommeil et concentration déclarés par les
  utilisateurs, absents de l'enquête. Agrégés, et seulement à partir de
  ``UTILISATEURS_MINIMUM`` personnes, pour ne jamais exposer la réponse de quelqu'un.
- **Historique personnel** (``statistiques_personnelles``).

Après un import recalculé par l'administrateur, le marqueur ``<dossier des imports>/actif.json``
désigne ``data/imports/<n°>/processed`` comme source des indicateurs. Le modèle de prédiction,
lui, n'est jamais remplacé automatiquement.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppError
from app.models.prediction import Prediction
from app.models.utilisateur import Utilisateur
from app.services.prediction import (
    niveau_du_score,
    obtenir_modele,
    rendre_src_importable,
    trouver_racine_projet,
)

logger = logging.getLogger("pfa.indicateurs")

COMMANDE_PIPELINE = "python -m src.data_processing.pipeline (depuis la racine du dépôt)"
NOM_JEU_NETTOYE = "jeu_nettoye.csv"
# En dessous, une moyenne de la plateforme pourrait révéler la réponse d'une personne.
UTILISATEURS_MINIMUM = 5
# Marqueur de l'import actif, dans le dossier des imports.
FICHIER_IMPORT_ACTIF = "actif.json"
# Points de l'évolution personnelle renvoyés (les plus récents).
POINTS_EVOLUTION_MAX = 50

AVERTISSEMENT_REFERENCE = (
    "Indicateurs d'une enquête réelle (étudiants en informatique, Bangladesh) utilisée pour entraîner le modèle. "
    "Ils ne décrivent pas les utilisateurs de la plateforme. Les facteurs associés sont des corrélations, pas des "
    "causes."
)
AVERTISSEMENT_IMPORT = (
    "Indicateurs du jeu importé par un administrateur. Ils ne décrivent pas les utilisateurs de la plateforme, et le "
    "modèle de prédiction n'est pas réentraîné automatiquement. Les facteurs associés sont des corrélations, pas des "
    "causes."
)
AVERTISSEMENT_PERSONNEL = (
    "Statistiques calculées sur vos seules prédictions enregistrées. Chaque score est une "
    "estimation du modèle à partir de vos saisies, pas une mesure."
)


class IndicateursIndisponibles(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=503)


# --- Indicateurs de l'enquête ------------------------------------------------------------


def charger_jeu_prepare(racine: Path | None = None, dossier: Path | None = None) -> tuple[Any, dict[str, Any]]:
    """Jeu nettoyé, en unités d'origine, et sa description (``data/processed`` par défaut)."""
    racine = racine or trouver_racine_projet()
    rendre_src_importable(racine)
    import pandas as pd

    from src.data_processing.pipeline import CIBLE, COLONNES_EXPLICATIVES

    chemin = (dossier or racine / "data" / "processed") / NOM_JEU_NETTOYE
    if not chemin.is_file():
        raise IndicateursIndisponibles(f"Jeu préparé absent ({chemin}). Lancer : {COMMANDE_PIPELINE}.")
    df = pd.read_csv(chemin)
    attendues = [*COLONNES_EXPLICATIVES, CIBLE]
    if not set(attendues) <= set(df.columns) or df.empty:
        raise IndicateursIndisponibles(f"{NOM_JEU_NETTOYE} n'a pas les colonnes attendues. Relancer : {COMMANDE_PIPELINE}.")
    # Un jeu préparé avant l'exclusion d'une variable (VARIABLES_EXCLUES) la contient encore : on l'ignore.
    df = df[attendues]
    return df, {
        "type": "jeu_reference",
        "description": "Students Academic Performance Evaluation Dataset (Mendeley Data), nettoyé",
        "lignes": int(len(df)),
    }


def calculer(racine: Path | None = None, import_actif: dict[str, Any] | None = None) -> dict[str, Any]:
    """Réponse complète de /dashboard/indicators (source, avertissement, indicateurs).

    ``import_actif`` (``{"import_id": n, "dossier": "data/imports/0001"}``) : indicateurs
    calculés sur le jeu préparé de cet import au lieu de ``data/processed``.
    """
    racine = racine or trouver_racine_projet()
    if import_actif is None:
        df, source = charger_jeu_prepare(racine)
        avertissement = AVERTISSEMENT_REFERENCE
    else:
        df, source = charger_jeu_prepare(racine, racine / import_actif["dossier"] / "processed")
        source.update(
            type="jeu_importe",
            description=f"Jeu importé n°{import_actif['import_id']} ({import_actif['dossier']}), nettoyé",
            import_id=int(import_actif["import_id"]),
        )
        avertissement = AVERTISSEMENT_IMPORT
    from src.exploratory_analysis.indicators import calculer_indicateurs

    return {"source": source, "avertissement": avertissement, "indicateurs": calculer_indicateurs(df)}


# --- Import actif (marqueur actif.json) ------------------------------------------------------


def lire_import_actif() -> dict[str, Any] | None:
    """Import dont les indicateurs sont servis, ou None (source par défaut : data/processed)."""
    chemin = settings.dossier_imports / FICHIER_IMPORT_ACTIF
    if not chemin.is_file():
        return None
    try:
        marqueur = json.loads(chemin.read_text(encoding="utf-8"))
        return {"import_id": int(marqueur["import_id"]), "dossier": str(marqueur["dossier"])}
    except (ValueError, KeyError, TypeError):
        logger.error("Marqueur %s illisible : source par défaut (data/processed).", chemin)
        return None


def _ecrire_marqueur(import_actif: dict[str, Any] | None) -> None:
    chemin = settings.dossier_imports / FICHIER_IMPORT_ACTIF
    if import_actif is None:
        chemin.unlink(missing_ok=True)
        return
    chemin.parent.mkdir(parents=True, exist_ok=True)
    provisoire = chemin.with_suffix(".tmp")
    provisoire.write_text(json.dumps(import_actif, ensure_ascii=False), encoding="utf-8")
    os.replace(provisoire, chemin)  # remplacement atomique


def activer_import(import_id: int, dossier: str, racine: Path | None = None) -> dict[str, Any]:
    """Calcule les indicateurs de l'import, puis seulement le déclare actif. Lève AppError sinon."""
    global _indicateurs, _erreur
    import_actif = {"import_id": int(import_id), "dossier": dossier}
    resultat = calculer(racine, import_actif)
    _ecrire_marqueur(import_actif)
    _indicateurs, _erreur = resultat, None
    logger.info("Indicateurs servis depuis l'import n°%d (%d lignes).", import_id, resultat["source"]["lignes"])
    return resultat


def desactiver_import(racine: Path | None = None) -> None:
    """Revient aux indicateurs de data/processed."""
    _ecrire_marqueur(None)
    initialiser(racine, forcer=True)


_indicateurs: dict[str, Any] | None = None
_erreur: str | None = None


def initialiser(racine: Path | None = None, forcer: bool = False) -> None:
    """Calcule les indicateurs au démarrage. Ne lève pas : un échec est journalisé et mémorisé.

    Si un import est actif mais que son dossier est inutilisable, la source par défaut
    (data/processed) est utilisée, et l'erreur est journalisée.
    """
    global _indicateurs, _erreur
    if _indicateurs is not None and not forcer:
        return
    import_actif = lire_import_actif()
    if import_actif is not None:
        try:
            _indicateurs, _erreur = calculer(racine, import_actif), None
            logger.info("Indicateurs calculés depuis l'import n°%d.", import_actif["import_id"])
            return
        except AppError as exc:
            logger.error("Import actif n°%d inutilisable (%s) : retour à data/processed.",
                         import_actif["import_id"], exc.message)
    try:
        _indicateurs, _erreur = calculer(racine), None
    except AppError as exc:
        _indicateurs, _erreur = None, exc.message
        logger.error("Indicateurs du tableau de bord indisponibles : %s", exc.message)
        return
    logger.info("Indicateurs de l'enquête calculés (%d lignes).", _indicateurs["source"]["lignes"])


def indicateurs_reference() -> dict[str, Any]:
    if _indicateurs is None:
        raise IndicateursIndisponibles(_erreur or "Indicateurs non calculés : l'API n'a pas encore démarré.")
    return _indicateurs


def importance_shap_globale() -> dict[str, Any]:
    """Importance SHAP globale du modèle chargé (moyenne des |SHAP| sur la validation)."""
    charge = obtenir_modele()
    importance = charge.importance_globale
    return {
        "source": {
            "type": "jeu_reference",
            "description": "Étudiants de l'enquête mis de côté pour la validation",
            "lignes": importance["lignes"],
        },
        "methode": importance["methode"],
        "unite": importance["unite"],
        "valeur_de_base": importance["valeur_de_base"],
        "variables": importance["variables"],
        "avertissement": importance["avertissement"],
        "version_modele": charge.version,
    }


# --- Habitudes déclarées sur la plateforme -----------------------------------------------------


def habitudes_plateforme(db: Session) -> dict[str, Any]:
    """Sommeil moyen et niveaux de concentration, d'après la dernière saisie de chaque utilisateur."""
    rendre_src_importable(trouver_racine_projet())
    from src.exploratory_analysis.indicators import (
        NIVEAUX,
        SEUIL_CONCENTRATION_ELEVEE,
        SEUIL_CONCENTRATION_FAIBLE,
    )

    from app.services.plateforme import dernieres_predictions

    saisies = [
        s for s in db.scalars(select(Prediction.saisie).where(Prediction.id.in_(dernieres_predictions())))
        if "sommeil" in s and "concentration" in s
    ]
    reponse: dict[str, Any] = {
        "source": {"type": "plateforme", "description": "Dernière saisie de chaque utilisateur, anonyme"},
        "utilisateurs": len(saisies),
        "utilisateurs_minimum": UTILISATEURS_MINIMUM,
        "moyenne_heures_sommeil": None,
        "repartition_niveaux_concentration": None,
    }
    if len(saisies) < UTILISATEURS_MINIMUM:
        return reponse
    effectifs = dict.fromkeys(NIVEAUX, 0)
    for saisie in saisies:
        valeur = saisie["concentration"]
        effectifs["faible" if valeur < SEUIL_CONCENTRATION_FAIBLE else
                  "moyen" if valeur < SEUIL_CONCENTRATION_ELEVEE else "eleve"] += 1
    reponse["moyenne_heures_sommeil"] = round(sum(s["sommeil"] for s in saisies) / len(saisies), 2)
    reponse["repartition_niveaux_concentration"] = {
        "variable": "concentration",
        "seuils": {"faible_si_inferieur_a": SEUIL_CONCENTRATION_FAIBLE, "eleve_a_partir_de": SEUIL_CONCENTRATION_ELEVEE},
        "niveaux": [
            {"niveau": n, "effectif": e, "pourcentage": round(100 * e / len(saisies), 2)} for n, e in effectifs.items()
        ],
    }
    return reponse


# --- Statistiques personnelles ---------------------------------------------------------------


def statistiques_personnelles(db: Session, utilisateur: Utilisateur) -> dict[str, Any]:
    """Nombre de prédictions, dernier score et évolution, pour le seul utilisateur connecté."""
    filtre = Prediction.utilisateur_id == utilisateur.id
    nombre, moyenne, meilleur, plus_bas = db.execute(
        select(func.count(), func.avg(Prediction.score), func.max(Prediction.score), func.min(Prediction.score))
        .where(filtre)
    ).one()
    recentes = list(
        db.scalars(
            select(Prediction)
            .where(filtre)
            .order_by(Prediction.cree_le.desc(), Prediction.id.desc())
            .limit(POINTS_EVOLUTION_MAX)
        )
    )
    evolution = [{"id": p.id, "cree_le": p.cree_le, "score": p.score} for p in reversed(recentes)]
    derniere = recentes[0] if recentes else None
    return {
        "source": {"type": "historique_personnel", "description": "Vos prédictions enregistrées."},
        "avertissement": AVERTISSEMENT_PERSONNEL,
        "nombre_predictions": int(nombre),
        "dernier_score": derniere.score if derniere else None,
        "dernier_niveau": niveau_du_score(derniere.score) if derniere else None,
        "derniere_prediction_le": derniere.cree_le if derniere else None,
        "variation_depuis_precedente": (
            round(recentes[0].score - recentes[1].score, 2) if len(recentes) >= 2 else None
        ),
        "score_moyen": round(float(moyenne), 2) if moyenne is not None else None,
        "meilleur_score": meilleur,
        "score_le_plus_bas": plus_bas,
        "evolution": evolution,
    }
