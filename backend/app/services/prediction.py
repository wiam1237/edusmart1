"""Modèle final et référence SHAP, chargés une seule fois au démarrage de l'API.

Le code ML vit à la racine du dépôt (``src/``) et ses fichiers dans ``models/`` :
l'API ne réentraîne rien. Elle réutilise ``src.machine_learning.model_store`` (chargement
contrôlé, ``predire_un_etudiant``) et ``src.explainability.shap_explainer``
(``expliquer_un_etudiant``, qui utilise la bibliothèque ``shap``).

Le formulaire a deux sortes de champs : les variables du modèle (``source = "modele"``) et
les habitudes déclarées (``source = "declare"`` : sommeil, stress, concentration, devoirs),
absentes de l'enquête, qui ne servent qu'aux conseils.

Emplacement du code ML
----------------------
La racine du projet est le premier dossier parent qui contient ``src/paths.py`` :
- en local, la racine du dépôt (parent de ``backend/``) ;
- dans Docker, ``/app``, où ``src/`` et ``models/`` sont montés en lecture seule.

Démarrage
---------
``initialiser()`` (appelé par le lifespan de ``app.main``) charge et contrôle :
le pipeline (version de scikit-learn, empreinte du fichier), ses métadonnées, la
référence SHAP (même empreinte de modèle) et l'importance globale, puis prédit
l'exemple de contrôle des métadonnées, qui doit redonner le score enregistré.

En cas d'échec (``models/`` vide, fichier absent ou incompatible), l'API démarre quand
même : l'erreur est journalisée une fois et les routes qui ont besoin du modèle
répondent 503 avec le même message, qui dit quelle commande lancer.

Prédiction (``predire``)
------------------------
``predire_un_etudiant`` donne le score affiché, ``expliquer_un_etudiant`` l'explication
SHAP ; la prédiction est enregistrée avec la saisie, le score brut et borné, l'explication
et la version du modèle (empreinte de ``modele_final.json``). Le niveau (faible / moyen /
élevé) reprend les seuils de productivité de ``indicators.py``. Les recommandations du
moteur ``src.recommendations.engine`` sont calculées et enregistrées avec la prédiction.

Historique : ``lister_predictions`` (la plus récente d'abord, filtrable par utilisateur),
``obtenir_prediction_de`` (404 si la prédiction est celle d'un autre compte) et
``supprimer_prediction``.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import AppError
from app.models.prediction import Prediction
from app.models.utilisateur import Utilisateur

logger = logging.getLogger("pfa.prediction")

COMMANDES_MODELES = (
    "python -m src.machine_learning.model_store, puis python -m src.explainability.shap_explainer "
    "(depuis la racine du dépôt)"
)


class ModeleIndisponible(AppError):
    """Le modèle ou ses fichiers ne sont pas utilisables : réponse 503 avec un message clair."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=503)


# --- Accès au code ML (src/) -----------------------------------------------------------


def trouver_racine_projet(depart: Path | None = None) -> Path:
    """Premier dossier parent de ``depart`` (ce fichier par défaut) qui contient ``src/paths.py``."""
    depart = (depart or Path(__file__)).resolve()
    for parent in depart.parents:
        if (parent / "src" / "paths.py").is_file():
            return parent
    raise ModeleIndisponible(
        "Code ML introuvable : aucun dossier parent de l'API ne contient src/paths.py. "
        "En local, lancer l'API depuis le dépôt complet ; dans Docker, vérifier le volume "
        "./src:/app/src (docker-compose.yml)."
    )


def rendre_src_importable(racine: Path) -> None:
    """Ajoute la racine du projet à ``sys.path`` pour que ``import src...`` fonctionne."""
    chemin = str(racine)
    if chemin not in sys.path:
        sys.path.insert(0, chemin)


def empreinte_fichier(chemin: Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


# --- Chargement ------------------------------------------------------------------------------


@dataclass(frozen=True)
class ModeleCharge:
    """Tout ce que l'API garde en mémoire du modèle final."""

    dossier_modeles: Path
    modele: Any  # sklearn.pipeline.Pipeline
    metadonnees: dict[str, Any]
    reference_shap: dict[str, Any]
    importance_globale: dict[str, Any]
    # Empreinte SHA-256 de modele_final.json, enregistrée avec chaque prédiction.
    version: str

    @property
    def variables(self) -> list[dict[str, Any]]:
        return list(self.metadonnees["variables"])


def charger(dossier_modeles: Path | None = None) -> ModeleCharge:
    """Charge et contrôle le modèle, sa référence SHAP et l'importance globale.

    Lève ``ModeleIndisponible`` avec un message qui dit quoi faire si quelque chose manque
    ou ne correspond pas.
    """
    racine = trouver_racine_projet()
    rendre_src_importable(racine)
    dossier = Path(dossier_modeles) if dossier_modeles is not None else racine / "models"
    if not dossier.is_dir() or not any(dossier.iterdir()):
        raise ModeleIndisponible(
            f"Aucun modèle entraîné : le dossier {dossier} est vide ou absent. Lancer : {COMMANDES_MODELES}."
        )

    try:
        from src.explainability.shap_explainer import NOM_IMPORTANCE, charger_reference, expliquer_un_etudiant
        from src.machine_learning.model_store import (
            NOM_METADONNEES,
            ModeleIncompatible,
            charger_metadonnees,
            charger_modele,
            predire_un_etudiant,
        )
    except ImportError as exc:  # dépendance absente (scikit-learn, pandas...) dans l'environnement de l'API
        raise ModeleIndisponible(
            f"Impossible d'importer le code ML ({exc}). Installer backend/requirements.txt."
        ) from exc

    try:
        metadonnees = charger_metadonnees(dossier)
        modele = charger_modele(dossier)
        reference = charger_reference(dossier, metadonnees)
        chemin_importance = dossier / NOM_IMPORTANCE
        if not chemin_importance.is_file():
            raise FileNotFoundError(f"{chemin_importance} absent.")
        importance = json.loads(chemin_importance.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ModeleIndisponible(f"Fichier du modèle manquant : {exc} Lancer : {COMMANDES_MODELES}.") from exc
    except ModeleIncompatible as exc:
        raise ModeleIndisponible(f"Modèle inutilisable : {exc}") from exc

    if importance.get("fichier_modele", {}).get("sha256") != metadonnees["fichier_modele"]["sha256"]:
        raise ModeleIndisponible(
            f"{NOM_IMPORTANCE} ne correspond pas au modèle sauvegardé : relancer "
            "python -m src.explainability.shap_explainer."
        )

    # Contrôle de bout en bout, qui remplit aussi le cache de model_store : l'exemple
    # enregistré à l'entraînement doit redonner exactement le même score.
    exemple = metadonnees["exemple_de_controle"]
    score = predire_un_etudiant(exemple["saisie"], dossier)
    expliquer_un_etudiant(exemple["saisie"], dossier)  # prépare SHAP : la première prédiction reste rapide
    if score != exemple["score"]:
        raise ModeleIndisponible(
            f"L'exemple de contrôle donne {score} au lieu de {exemple['score']} : modèle à réentraîner."
        )

    return ModeleCharge(
        dossier_modeles=dossier,
        modele=modele,
        metadonnees=metadonnees,
        reference_shap=reference,
        importance_globale=importance,
        version=empreinte_fichier(dossier / NOM_METADONNEES),
    )


# --- État partagé par l'API ------------------------------------------------------------------

_modele: ModeleCharge | None = None
_erreur: str | None = None


def initialiser(dossier_modeles: Path | None = None, forcer: bool = False) -> None:
    """Charge le modèle au démarrage. Ne lève pas : un échec est journalisé et mémorisé.

    Sans ``forcer``, un modèle déjà chargé est gardé (les tests démarrent l'API plusieurs fois).
    """
    global _modele, _erreur
    if _modele is not None and not forcer:
        return
    try:
        _modele, _erreur = charger(dossier_modeles), None
    except ModeleIndisponible as exc:
        _modele, _erreur = None, exc.message
        logger.error("Modèle de prédiction indisponible : %s", exc.message)
        return
    logger.info(
        "Modèle chargé : %s, %d variables, version %s.",
        _modele.metadonnees["nom_modele"],
        len(_modele.variables),
        _modele.version[:12],
    )


def obtenir_modele() -> ModeleCharge:
    """Modèle chargé au démarrage ; ``ModeleIndisponible`` (503) sinon."""
    if _modele is None:
        raise ModeleIndisponible(
            _erreur or "Modèle de prédiction non chargé : l'API n'a pas encore démarré."
        )
    return _modele


def etat_modele() -> str:
    """« up » si le modèle est chargé, « down » sinon (route de santé)."""
    return "up" if _modele is not None else "down"


# --- Niveau du score ----------------------------------------------------------------------------

AVERTISSEMENT_ESTIMATION = (
    "Ce score estime votre moyenne générale, ramenée sur 100. Le modèle a appris sur une enquête réelle menée "
    "dans une université du Bangladesh : il peut se tromper, surtout dans un autre système de notes. Ce n'est ni "
    "une note officielle, ni un diagnostic."
)
LIBELLES_NIVEAUX = {"faible": "Faible", "moyen": "Moyen", "eleve": "Élevé"}


def seuils_niveaux() -> dict[str, float]:
    """Seuils de productivité de ``src/exploratory_analysis/indicators.py`` (les mêmes que le tableau de bord)."""
    rendre_src_importable(trouver_racine_projet())
    from src.exploratory_analysis.indicators import SEUIL_PRODUCTIVITE_ELEVEE, SEUIL_PRODUCTIVITE_FAIBLE

    return {"faible_si_inferieur_a": SEUIL_PRODUCTIVITE_FAIBLE, "eleve_a_partir_de": SEUIL_PRODUCTIVITE_ELEVEE}


def niveau_du_score(score: float) -> dict[str, Any]:
    """Même règle que les indicateurs : < seuil bas → faible ; < seuil haut → moyen ; sinon élevé."""
    seuils = seuils_niveaux()
    if score < seuils["faible_si_inferieur_a"]:
        code = "faible"
    elif score < seuils["eleve_a_partir_de"]:
        code = "moyen"
    else:
        code = "eleve"
    return {"code": code, "libelle": LIBELLES_NIVEAUX[code], "seuils": seuils}


# --- Schéma du formulaire ------------------------------------------------------------------------


# Ordre d'affichage : d'abord ce que l'étudiant peut changer.
ORDRE_FORMULAIRE = (
    "heures_etude", "heures_reseaux", "presence", "devoirs_a_temps", "sommeil", "stress", "concentration",
    "sgpa_precedent", "semestre", "credits",
)
AIDES = {
    "sgpa_precedent": "Sur 4. Si votre note est sur 20, divisez-la par 5 : c'est une approximation.",
    "presence": "Part des cours suivis ce semestre.",
    "credits": "Total de crédits validés depuis le début de vos études.",
    "semestre": "Numéro du semestre depuis le début des études. L'estimation demande au moins un semestre terminé.",
    "concentration": "0 : aucune concentration ; 100 : très bonne concentration.",
    "stress": "1 : très calme ; 10 : extrêmement stressé.",
}


def champs_du_formulaire(charge: ModeleCharge) -> list[dict[str, Any]]:
    """Variables du modèle puis habitudes déclarées, dans l'ordre d'affichage."""
    from src.explainability.shap_explainer import MODALITES
    from src.recommendations.engine import CHAMPS_DECLARES

    champs = [
        {
            "nom": v["nom"],
            **charge.reference_shap["libelles"][v["nom"]],
            "source": "modele",
            "entier": v["entier"],
            "bornes_valides": v["bornes_valides"],
            "bornes_observees": v["bornes_observees_entrainement"],
            "valeur_par_defaut": v["mediane_entrainement"],
        }
        for v in charge.variables
    ]
    champs += [{**c, "source": "declare", "bornes_observees": {"min": None, "max": None}} for c in CHAMPS_DECLARES]
    for champ in champs:
        champ["aide"] = AIDES.get(champ["nom"])
        champ["options"] = [{"valeur": v, "libelle": t} for v, t in MODALITES.get(champ["nom"], {}).items()]
    rang = {nom: i for i, nom in enumerate(ORDRE_FORMULAIRE)}
    return sorted(champs, key=lambda c: rang.get(c["nom"], len(rang)))


def schema_formulaire() -> dict[str, Any]:
    """Champs du formulaire : libellés, unités, bornes, aide, et rôle dans le calcul."""
    charge = obtenir_modele()
    sortie = charge.metadonnees["sortie"]
    return {
        "champs": [
            {
                "nom": c["nom"],
                "libelle": c["libelle"],
                "unite": c["unite"],
                "type": "number",
                "source": c["source"],
                "pas": 1 if c["entier"] else 0.01 if c["nom"] == "sgpa_precedent" else 0.5,
                "minimum": c["bornes_valides"]["min"],
                "maximum": c["bornes_valides"]["max"],
                "minimum_observe": c["bornes_observees"]["min"],
                "maximum_observe": c["bornes_observees"]["max"],
                "valeur_par_defaut": c["valeur_par_defaut"],
                "aide": c["aide"],
                "options": c["options"],
            }
            for c in champs_du_formulaire(charge)
        ],
        "score": {"minimum": sortie["minimum"], "maximum": sortie["maximum"], "decimales": sortie["decimales"]},
        "niveaux": seuils_niveaux(),
        "erreur_moyenne": round(charge.metadonnees["metriques_validation"]["mae"], 1),
        "avertissement": AVERTISSEMENT_ESTIMATION,
        "version_modele": charge.version,
    }


# --- Prédiction et historique ----------------------------------------------------------------------

TAILLE_PAGE_MAX = 100
CLES_EXPLICATION = ("valeur_de_base", "somme_contributions", "unite", "contributions", "bornage", "avertissement")


class SaisieRefusee(Exception):
    """Saisie refusée par le modèle ; ``erreurs`` associe un message à chaque champ.

    ``prefixe`` situe les champs dans le corps de la requête (par exemple ``("modifications",)``).
    """

    def __init__(self, erreurs: dict[str, str], prefixe: tuple[str, ...] = ()) -> None:
        self.erreurs = dict(erreurs)
        self.prefixe = prefixe
        super().__init__("Saisie refusée : " + ", ".join(self.erreurs))


class PredictionIntrouvable(AppError):
    def __init__(self) -> None:
        super().__init__("Prédiction introuvable.", status_code=404)


def valider_formulaire(charge: ModeleCharge, saisie: Any) -> tuple[dict[str, float], dict[str, float]]:
    """Valide tous les champs ensemble ; renvoie (saisie complète, variables du modèle seules).

    Lève ``SaisieInvalide`` avec un message par champ.
    """
    from src.machine_learning.model_store import SaisieInvalide, valider_saisie

    champs = champs_du_formulaire(charge)
    valeurs = valider_saisie(saisie, {"variables": champs})
    non_entiers = {c["nom"]: "nombre entier attendu" for c in champs if c["entier"] and valeurs[c["nom"]] % 1}
    if non_entiers:
        raise SaisieInvalide(non_entiers)
    return valeurs, {v["nom"]: valeurs[v["nom"]] for v in charge.variables}


def predire(db: Session, utilisateur: Utilisateur, saisie: dict[str, Any]) -> Prediction:
    """Prédit, explique et enregistre une prédiction pour ``utilisateur``.

    Lève ``SaisieRefusee`` (un message par champ) si la saisie ne passe pas la validation
    du modèle, et ``ModeleIndisponible`` (503) si le modèle n'est pas chargé.
    """
    charge = obtenir_modele()
    from src.explainability.shap_explainer import expliquer_un_etudiant
    from src.machine_learning.model_store import SaisieInvalide, predire_un_etudiant

    try:
        valeurs, variables = valider_formulaire(charge, saisie)
        score = predire_un_etudiant(variables, charge.dossier_modeles)
        explication = expliquer_un_etudiant(variables, charge.dossier_modeles)
    except SaisieInvalide as exc:
        raise SaisieRefusee(exc.erreurs) from None
    if explication["score_predit"] != score:  # les deux fonctions partagent le modèle : jamais attendu
        raise RuntimeError("Score de l'explication différent du score prédit.")

    prediction = Prediction(
        utilisateur_id=utilisateur.id,
        saisie=valeurs,
        score_brut=float(explication["score_brut"]),
        score=float(score),
        score_borne=bool(explication["score_borne"]),
        explication={cle: explication[cle] for cle in CLES_EXPLICATION},
        recommandations=calculer_recommandations(valeurs, explication),
        version_modele=charge.version,
    )
    db.add(prediction)
    db.commit()
    db.refresh(prediction)
    logger.info("Prédiction %d enregistrée pour l'utilisateur %d.", prediction.id, utilisateur.id)
    return prediction


def lister_predictions(
    db: Session, page: int = 1, taille: int = 20, utilisateur_id: int | None = None
) -> tuple[list[Prediction], int, int]:
    """Page de prédictions, la plus récente d'abord ; renvoie (éléments, total, nombre de pages).

    ``utilisateur_id`` limite la liste aux prédictions d'un utilisateur (historique personnel
    ou filtre de l'administrateur).
    """
    filtre = [] if utilisateur_id is None else [Prediction.utilisateur_id == utilisateur_id]
    total = db.scalar(select(func.count()).select_from(Prediction).where(*filtre)) or 0
    elements = list(
        db.scalars(
            select(Prediction)
            .options(selectinload(Prediction.utilisateur))
            .where(*filtre)
            .order_by(Prediction.cree_le.desc(), Prediction.id.desc())
            .offset((page - 1) * taille)
            .limit(taille)
        )
    )
    return elements, total, max(1, math.ceil(total / taille))


def obtenir_prediction_de(db: Session, utilisateur: Utilisateur, prediction_id: int) -> Prediction:
    """Prédiction de ``utilisateur`` ; 404 si elle n'existe pas ou appartient à un autre compte.

    Même réponse dans les deux cas : un utilisateur ne peut pas savoir si l'identifiant d'un
    autre existe.
    """
    prediction = db.get(Prediction, prediction_id)
    if prediction is None or prediction.utilisateur_id != utilisateur.id:
        raise PredictionIntrouvable()
    return prediction


def supprimer_prediction(db: Session, prediction: Prediction) -> None:
    db.delete(prediction)
    db.commit()
    logger.info("Prédiction %d supprimée.", prediction.id)


# --- Recommandations et simulation -------------------------------------------------------------


class RecommandationsIndisponibles(AppError):
    def __init__(self) -> None:
        super().__init__(
            "Cette prédiction a été faite avec une autre version du modèle et n'a pas de "
            "recommandations enregistrées : refaire une prédiction pour en obtenir.",
            status_code=409,
        )


class SimulationImpossible(AppError):
    def __init__(self) -> None:
        super().__init__(
            "Cette prédiction vient d'un ancien formulaire : refaire une prédiction pour lancer une simulation.",
            status_code=409,
        )


def calculer_recommandations(valeurs: dict[str, float], explication: dict[str, Any]) -> dict[str, Any]:
    """Conseils du moteur de règles pour une saisie validée et son explication SHAP."""
    from src.recommendations.engine import recommander

    return recommander(valeurs, explication)


def recommandations_de(prediction: Prediction) -> dict[str, Any]:
    """Recommandations enregistrées ; recalculées si elles manquent et que le modèle est le même (409 sinon)."""
    if prediction.recommandations is not None:
        return prediction.recommandations
    if prediction.version_modele != obtenir_modele().version:
        raise RecommandationsIndisponibles()
    return calculer_recommandations(prediction.saisie, prediction.explication)


def simuler(
    db: Session,
    utilisateur: Utilisateur,
    modifications: dict[str, Any],
    prediction_id: int | None = None,
    base: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Score estimé après modification de certaines valeurs, sans rien enregistrer.

    Départ : une prédiction de ``utilisateur`` (404 sinon) ou une saisie complète ``base``.
    Lève ``SaisieRefusee`` (champs situés sous ``base`` ou ``modifications``).
    """
    charge = obtenir_modele()
    from src.machine_learning.model_store import SaisieInvalide, predire_un_etudiant
    from src.recommendations.engine import MENTION_SIMULATION, valeurs_hors_plage_saine

    depart = base if prediction_id is None else obtenir_prediction_de(db, utilisateur, prediction_id).saisie
    try:
        depart, variables_depart = valider_formulaire(charge, depart)
    except SaisieInvalide as exc:
        if prediction_id is not None:
            raise SimulationImpossible() from None
        raise SaisieRefusee(exc.erreurs, ("base",)) from None
    try:
        simulee, variables_simulees = valider_formulaire(charge, {**depart, **modifications})
    except SaisieInvalide as exc:
        raise SaisieRefusee(exc.erreurs, ("modifications",)) from None

    score_initial = predire_un_etudiant(variables_depart, charge.dossier_modeles)
    score_simule = predire_un_etudiant(variables_simulees, charge.dossier_modeles)
    return {
        "prediction_id": prediction_id,
        "score_initial": score_initial,
        "score_simule": score_simule,
        "ecart": round(score_simule - score_initial, 2),
        "niveau_initial": niveau_du_score(score_initial),
        "niveau_simule": niveau_du_score(score_simule),
        "variations": [
            {
                "variable": c["nom"],
                "libelle": c["libelle"],
                "unite": c["unite"],
                "valeur_initiale": depart[c["nom"]],
                "valeur_simulee": simulee[c["nom"]],
                "dans_le_calcul": c["source"] == "modele",
            }
            for c in champs_du_formulaire(charge)
            if simulee[c["nom"]] != depart[c["nom"]]
        ],
        "avertissements": valeurs_hors_plage_saine(simulee),
        "mention": MENTION_SIMULATION,
    }
