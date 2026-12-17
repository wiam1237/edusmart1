"""Contrats du tableau de bord. Enquête, plateforme et historique personnel restent dans des réponses séparées."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.prediction import Niveau


class SourceEnquete(BaseModel):
    type: Literal["jeu_reference"]
    description: str
    lignes: int


class SourceIndicateursEnquete(BaseModel):
    """``jeu_reference`` (data/processed) ou ``jeu_importe`` (importé puis recalculé par un administrateur)."""

    type: Literal["jeu_reference", "jeu_importe"]
    description: str
    lignes: int
    import_id: int | None = Field(None, description="Numéro de l'import si type = jeu_importe.")


class SourceHabitudes(BaseModel):
    type: Literal["plateforme"]
    description: str


class HabitudesPlateforme(BaseModel):
    """Sommeil et concentration, absents de l'enquête : saisis par les utilisateurs, et agrégés."""

    source: SourceHabitudes
    utilisateurs: int
    utilisateurs_minimum: int = Field(description="En dessous, les valeurs restent nulles (confidentialité).")
    moyenne_heures_sommeil: float | None
    repartition_niveaux_concentration: dict[str, Any] | None


class IndicateursReference(BaseModel):
    """Indicateurs de ``src/exploratory_analysis/indicators.py``, et habitudes déclarées sur la plateforme."""

    source: SourceIndicateursEnquete
    avertissement: str
    indicateurs: dict[str, Any] = Field(description="Clés de DASHBOARD_INDICATORS, calculées sur l'enquête.")
    habitudes_plateforme: HabitudesPlateforme


class ImportanceVariable(BaseModel):
    rang: int
    variable: str
    libelle: str
    importance_moyenne_abs: float = Field(description="Moyenne des |SHAP|, en points de score.")
    part_pourcent: float
    sens: str


class ShapGlobal(BaseModel):
    source: SourceEnquete
    methode: str
    unite: str
    valeur_de_base: float
    variables: list[ImportanceVariable] = Field(description="Triées par importance décroissante.")
    avertissement: str
    version_modele: str


class PointEvolution(BaseModel):
    id: int
    cree_le: datetime
    score: float


class SourcePersonnelle(BaseModel):
    type: Literal["historique_personnel"]
    description: str


class StatistiquesPersonnelles(BaseModel):
    source: SourcePersonnelle
    avertissement: str
    nombre_predictions: int
    dernier_score: float | None
    dernier_niveau: Niveau | None
    derniere_prediction_le: datetime | None
    variation_depuis_precedente: float | None = Field(description="Dernier score moins l'avant-dernier.")
    score_moyen: float | None
    meilleur_score: float | None
    score_le_plus_bas: float | None
    evolution: list[PointEvolution] = Field(
        description="Jusqu'aux 50 dernières prédictions, de la plus ancienne à la plus récente."
    )
