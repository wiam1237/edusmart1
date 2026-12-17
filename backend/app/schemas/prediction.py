"""Contrats des prédictions : saisie du formulaire, résultat expliqué, historique, schéma du formulaire."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

EXEMPLE_SAISIE = {
    "heures_etude": 2, "heures_reseaux": 4, "presence": 80, "devoirs_a_temps": 85, "sommeil": 6.5, "stress": 6,
    "concentration": 60, "sgpa_precedent": 2.8, "semestre": 5, "credits": 60,
}


class SaisiePrediction(BaseModel):
    """Les champs de ``GET /predictions/schema``, qui dépendent du modèle entraîné.

    La validation (champ manquant ou inconnu, valeur non numérique ou hors bornes) est faite
    par le service, avec un message en français par champ (422, ``loc = ["body", "<champ>"]``).
    """

    model_config = ConfigDict(extra="allow", json_schema_extra={"examples": [EXEMPLE_SAISIE]})

    def valeurs_recues(self) -> dict[str, Any]:
        return self.model_dump(exclude_unset=True)


class Niveau(BaseModel):
    code: Literal["faible", "moyen", "eleve"]
    libelle: str
    seuils: dict[str, float] = Field(
        description="faible_si_inferieur_a et eleve_a_partir_de (constantes de indicators.py)."
    )


class Contribution(BaseModel):
    variable: str
    libelle: str
    unite: str
    valeur_saisie: float
    moyenne_reference: float
    contribution: float = Field(description="Points de score ajoutés (positif) ou retirés (négatif).")
    sens: Literal["augmente", "diminue", "neutre"]
    explication: str


class Bornage(BaseModel):
    applique: bool
    message: str | None


class Explication(BaseModel):
    """Explication SHAP : valeur de base + somme des contributions = score brut du modèle."""

    valeur_de_base: float
    somme_contributions: float
    unite: str
    contributions: list[Contribution] = Field(description="Triées par contribution absolue décroissante.")
    bornage: Bornage
    avertissement: str


class Recommandation(BaseModel):
    """Une recommandation : règle déclenchée, habitude concernée, objectif réaliste. Sans gain annoncé."""

    regle: str = Field(description="Identifiant de la règle (src/recommendations/engine.py).")
    variable: str
    libelle: str
    unite: str
    origine: Literal["modele", "declare"] = Field(
        description="modele : entre dans le calcul du score ; declare : habitude déclarée, pour les conseils seulement.")
    valeur_actuelle: float
    valeur_cible: float = Field(description="Objectif dans la plage saine, atteint par un petit pas.")
    ecart: float
    contribution_shap_actuelle: float | None
    raison: str
    priorite: Literal["haute", "moyenne", "basse"]
    titre: str
    conseil: str
    mention: str


class Recommandations(BaseModel):
    """Au plus trois recommandations, de la plus à la moins prioritaire."""

    recommandations: list[Recommandation]
    message: str
    avertissement: str


class PredictionResume(BaseModel):
    """Élément d'historique (sans l'explication détaillée)."""

    id: int
    cree_le: datetime
    saisie: dict[str, float]
    score: float = Field(description="Score affiché, borné à [0 ; 100] et arrondi au centième.")
    score_borne: bool
    niveau: Niveau
    version_modele: str = Field(description="Empreinte SHA-256 de models/modele_final.json.")


class PredictionSortie(PredictionResume):
    """Prédiction complète : score, niveau, explication SHAP et avertissement."""

    score_brut: float = Field(description="Sortie du modèle avant bornage.")
    explication: Explication
    recommandations: Recommandations | None = Field(
        None, description="Null pour une prédiction faite avant le moteur actuel."
    )
    avertissement: str


class PredictionAdminResume(PredictionResume):
    utilisateur_id: int
    utilisateur_email: str


class PagePredictions(BaseModel):
    elements: list[PredictionResume]
    total: int
    page: int
    taille: int
    pages: int


class PagePredictionsAdmin(BaseModel):
    elements: list[PredictionAdminResume]
    total: int
    page: int
    taille: int
    pages: int


class OptionChamp(BaseModel):
    valeur: int
    libelle: str


class ChampFormulaire(BaseModel):
    nom: str
    libelle: str
    unite: str
    type: Literal["number"] = "number"
    source: Literal["modele", "declare"] = Field(
        description="modele : utilisé pour calculer le score ; declare : utilisé pour les conseils seulement.")
    pas: float = Field(description="Pas de saisie ; 1 pour un nombre entier.")
    minimum: float | None = Field(description="Borne valide incluse (refusé en dessous).")
    maximum: float | None = Field(description="Borne valide incluse (refusé au-dessus).")
    minimum_observe: float | None = Field(description="Plus petite valeur vue à l'entraînement.")
    maximum_observe: float | None = Field(description="Plus grande valeur vue à l'entraînement.")
    valeur_par_defaut: float | None = Field(description="Pré-remplissage.")
    aide: str | None
    options: list[OptionChamp] = Field(description="Liste de choix, vide pour un nombre libre.")


class SchemaFormulaire(BaseModel):
    champs: list[ChampFormulaire] = Field(description="Dans l'ordre d'affichage.")
    score: dict[str, float | int] = Field(description="Échelle du score : minimum, maximum, décimales.")
    niveaux: dict[str, float] = Field(description="Seuils des niveaux faible / moyen / élevé.")
    erreur_moyenne: float = Field(description="Erreur absolue moyenne du modèle sur la validation, en points.")
    avertissement: str
    version_modele: str
