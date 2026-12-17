"""Tableau de bord.

- ``GET /dashboard/indicators`` (administrateur) : indicateurs de l'enquête, et habitudes agrégées
  de la plateforme ;
- ``GET /dashboard/shap-global`` (administrateur) : importance SHAP globale du modèle ;
- ``GET /dashboard/me`` (tout compte actif) : statistiques des prédictions de l'utilisateur connecté.

Un étudiant reçoit 403 sur les deux premières : l'espace étudiant ne montre que ses propres données.

Chaque réponse indique sa ``source`` : enquête, plateforme ou historique personnel.
"""

from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import Administrateur, SessionDep, UtilisateurActif
from app.schemas.dashboard import IndicateursReference, ShapGlobal, StatistiquesPersonnelles
from app.services import indicateurs

router = APIRouter(prefix="/dashboard", tags=["tableau de bord"])


@router.get("/indicators", response_model=IndicateursReference, summary="Indicateurs de l'enquête")
def indicateurs_reference(_admin: Administrateur, db: SessionDep) -> IndicateursReference:
    return IndicateursReference(
        **indicateurs.indicateurs_reference(), habitudes_plateforme=indicateurs.habitudes_plateforme(db))


@router.get("/shap-global", response_model=ShapGlobal, summary="Importance SHAP globale du modèle")
def shap_global(_admin: Administrateur) -> ShapGlobal:
    return ShapGlobal(**indicateurs.importance_shap_globale())


@router.get("/me", response_model=StatistiquesPersonnelles, summary="Mes statistiques de prédiction")
def mes_statistiques(utilisateur: UtilisateurActif, db: SessionDep) -> StatistiquesPersonnelles:
    return StatistiquesPersonnelles(**indicateurs.statistiques_personnelles(db, utilisateur))
