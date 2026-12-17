"""Indicateurs du tableau de bord, calculés à partir d'un DataFrame.

Chaque fonction est pure : elle ne modifie pas le DataFrame reçu et ne lit aucun
fichier. Les résultats sont des types simples (int, float, str, None, list, dict)
sérialisables en JSON, pour être servis tels quels par l'API.

Les seuils sont des constantes nommées, partagées avec l'API et le frontend.
Ils ont été fixés à partir de la distribution de l'enquête et restent fixes : un nouveau jeu de données
est classé avec les mêmes bornes, ce qui rend les répartitions comparables.

Les facteurs associés sont des corrélations : ils décrivent une association
statistique dans les données, pas un lien de cause à effet.
"""

from __future__ import annotations

import math
from typing import Any, Literal

import pandas as pd

from src.exploratory_analysis import DASHBOARD_INDICATORS

# --- Colonnes ---------------------------------------------------------------

COLONNE_PRODUCTIVITE = "productivity_score"
COLONNE_HEURES_ETUDE = "heures_etude"
COLONNE_HEURES_RESEAUX = "heures_reseaux"
COLONNE_PRESENCE = "presence"

# --- Niveaux -----------------------------------------------------------------

NIVEAU_FAIBLE = "faible"
NIVEAU_MOYEN = "moyen"
NIVEAU_ELEVE = "eleve"
NIVEAUX = (NIVEAU_FAIBLE, NIVEAU_MOYEN, NIVEAU_ELEVE)

# Règle commune : valeur < seuil bas -> faible ; seuil bas <= valeur < seuil haut -> moyen ;
# valeur >= seuil haut -> élevé.

# Productivité (moyenne générale ramenée sur 100). Dans l'enquête : Q1 = 72,5 et Q3 = 92,9,
# arrondis à 70 et 90, soit des moyennes de 2,8 et 3,6 sur 4.
SEUIL_PRODUCTIVITE_FAIBLE = 70.0
SEUIL_PRODUCTIVITE_ELEVEE = 90.0

# Concentration déclarée sur la plateforme (0 à 100).
SEUIL_CONCENTRATION_FAIBLE = 50.0
SEUIL_CONCENTRATION_ELEVEE = 80.0

# |r| >= 0,10 : seuil conventionnel d'une corrélation faible (Cohen).
SEUIL_CORRELATION_MINIMALE = 0.10

# Tranches du graphique interactif : (borne exclue, borne incluse, libellé).
TRANCHES: dict[str, tuple[tuple[float, float, str], ...]] = {
    COLONNE_HEURES_ETUDE: (
        (-1, 1, "0 à 1 h"), (1, 2, "2 h"), (2, 3, "3 h"), (3, 4, "4 h"), (4, 24, "5 h et plus")),
    COLONNE_HEURES_RESEAUX: (
        (-1, 1, "0 à 1 h"), (1, 2, "2 h"), (2, 3, "3 h"), (3, 5, "4 à 5 h"), (5, 24, "6 h et plus")),
    COLONNE_PRESENCE: (
        (-1, 70, "70 % ou moins"), (70, 80, "71 à 80 %"), (80, 90, "81 à 90 %"), (90, 99, "91 à 99 %"),
        (99, 100, "100 %")),
}

DECIMALES_MOYENNE = 2
DECIMALES_POURCENTAGE = 2
DECIMALES_CORRELATION = 3

MethodeCorrelation = Literal["pearson", "spearman"]


# --- Outils internes ---------------------------------------------------------


def _colonne(df: pd.DataFrame, colonne: str) -> pd.Series:
    """Renvoie la colonne demandée, ou lève une erreur explicite si elle est absente."""
    if colonne not in df.columns:
        raise KeyError(f"Colonne absente du jeu de données : {colonne!r}")
    return df[colonne]


def _arrondi(valeur: float, decimales: int) -> float | None:
    """Arrondit en float Python ; renvoie None pour une valeur non définie (NaN)."""
    valeur = float(valeur)
    return None if math.isnan(valeur) else round(valeur, decimales)


def _moyenne(df: pd.DataFrame, colonne: str) -> float | None:
    """Moyenne des valeurs renseignées ; None s'il n'y en a aucune."""
    return _arrondi(_colonne(df, colonne).mean(), DECIMALES_MOYENNE)


def _repartition_par_seuils(
    df: pd.DataFrame, colonne: str, seuil_bas: float, seuil_haut: float
) -> dict[str, Any]:
    """Classe chaque valeur en faible / moyen / élevé et compte les effectifs.

    Les pourcentages portent sur les valeurs renseignées. Les valeurs manquantes
    sont comptées à part, jamais rangées dans un niveau.
    """
    if seuil_bas >= seuil_haut:
        raise ValueError("Le seuil bas doit être strictement inférieur au seuil haut.")

    serie = _colonne(df, colonne)
    renseignees = serie.dropna()
    effectifs = {
        NIVEAU_FAIBLE: int((renseignees < seuil_bas).sum()),
        NIVEAU_MOYEN: int(((renseignees >= seuil_bas) & (renseignees < seuil_haut)).sum()),
        NIVEAU_ELEVE: int((renseignees >= seuil_haut).sum()),
    }
    total = len(renseignees)
    return {
        "variable": colonne,
        "seuils": {"faible_si_inferieur_a": seuil_bas, "eleve_a_partir_de": seuil_haut},
        "niveaux": [
            {
                "niveau": niveau,
                "effectif": effectifs[niveau],
                "pourcentage": (
                    round(effectifs[niveau] / total * 100, DECIMALES_POURCENTAGE) if total else None
                ),
            }
            for niveau in NIVEAUX
        ],
        "valeurs_renseignees": total,
        "valeurs_manquantes": int(serie.isna().sum()),
    }


# --- Indicateurs ---------------------------------------------------------------


def nombre_etudiants_analyses(df: pd.DataFrame) -> int:
    """Nombre de lignes réellement chargées (une ligne = un étudiant)."""
    return int(len(df))


def score_moyen_productivite(df: pd.DataFrame, colonne: str = COLONNE_PRODUCTIVITE) -> float | None:
    """Moyenne du score de productivité ; None si aucune valeur n'est renseignée."""
    return _moyenne(df, colonne)


def repartition_niveaux_productivite(
    df: pd.DataFrame,
    colonne: str = COLONNE_PRODUCTIVITE,
    seuil_bas: float = SEUIL_PRODUCTIVITE_FAIBLE,
    seuil_haut: float = SEUIL_PRODUCTIVITE_ELEVEE,
) -> dict[str, Any]:
    """Effectifs et pourcentages des niveaux de productivité faible / moyen / élevé."""
    return _repartition_par_seuils(df, colonne, seuil_bas, seuil_haut)


def moyenne_heures_etude(df: pd.DataFrame, colonne: str = COLONNE_HEURES_ETUDE) -> float | None:
    """Moyenne des heures d'étude par jour ; None si aucune valeur n'est renseignée."""
    return _moyenne(df, colonne)


def moyenne_heures_reseaux(df: pd.DataFrame, colonne: str = COLONNE_HEURES_RESEAUX) -> float | None:
    """Moyenne des heures de réseaux sociaux par jour."""
    return _moyenne(df, colonne)


def moyenne_presence(df: pd.DataFrame, colonne: str = COLONNE_PRESENCE) -> float | None:
    """Présence moyenne en cours, en pourcentage."""
    return _moyenne(df, colonne)


def score_par_tranche(df: pd.DataFrame, cible: str = COLONNE_PRODUCTIVITE) -> dict[str, list[dict[str, Any]]]:
    """Score moyen et effectif par tranche d'étude, de réseaux sociaux et de présence."""
    valeurs_cible = _colonne(df, cible)
    resultat = {}
    for variable, tranches in TRANCHES.items():
        serie = _colonne(df, variable)
        resultat[variable] = []
        for bas, haut, libelle in tranches:
            scores = valeurs_cible[(serie > bas) & (serie <= haut)].dropna()
            resultat[variable].append({
                "tranche": libelle,
                "effectif": int(len(scores)),
                "score_moyen": _arrondi(scores.mean(), DECIMALES_MOYENNE) if len(scores) else None,
            })
    return resultat


def facteurs_les_plus_associes(
    df: pd.DataFrame,
    cible: str = COLONNE_PRODUCTIVITE,
    methode: MethodeCorrelation = "pearson",
    seuil: float = SEUIL_CORRELATION_MINIMALE,
    nombre_max: int | None = None,
) -> list[dict[str, Any]]:
    """Variables numériques les plus corrélées à la cible, de la plus forte à la plus faible.

    La liste est calculée sur les colonnes présentes : rien n'est écrit à la main.
    Sont exclus la cible, les colonnes non numériques et les
    colonnes dont la corrélation n'est pas définie (colonne constante, par exemple).
    Seules les variables avec |corrélation| >= ``seuil`` sont gardées.

    ``sens`` vaut « positif » si la cible tend à augmenter avec la variable,
    « negatif » sinon. Il s'agit d'une association, pas d'un effet causal.
    """
    if methode not in ("pearson", "spearman"):
        raise ValueError(f"Méthode de corrélation inconnue : {methode!r}")
    if nombre_max is not None and nombre_max < 1:
        raise ValueError("nombre_max doit être au moins 1.")

    valeurs_cible = _colonne(df, cible)
    exclues = {cible}
    candidates = [c for c in df.select_dtypes(include="number").columns if c not in exclues]
    correlations = df[candidates].corrwith(valeurs_cible, method=methode).dropna()
    correlations = correlations[correlations.abs() >= seuil]
    ordre = correlations.abs().sort_values(ascending=False).index

    facteurs = [
        {
            "variable": str(variable),
            "correlation": round(float(correlations[variable]), DECIMALES_CORRELATION),
            "sens": "positif" if correlations[variable] > 0 else "negatif",
            "methode": methode,
        }
        for variable in ordre
    ]
    return facteurs if nombre_max is None else facteurs[:nombre_max]


def calculer_indicateurs(df: pd.DataFrame) -> dict[str, Any]:
    """Calcule tous les indicateurs du tableau de bord.

    Les clés sont exactement celles de ``DASHBOARD_INDICATORS``.
    """
    indicateurs: dict[str, Any] = {
        "nombre_etudiants_analyses": nombre_etudiants_analyses(df),
        "score_moyen_productivite": score_moyen_productivite(df),
        "repartition_niveaux_productivite": repartition_niveaux_productivite(df),
        "moyenne_heures_etude": moyenne_heures_etude(df),
        "moyenne_heures_reseaux": moyenne_heures_reseaux(df),
        "moyenne_presence": moyenne_presence(df),
        "score_par_tranche": score_par_tranche(df),
        "facteurs_les_plus_associes": facteurs_les_plus_associes(df),
    }
    return {cle: indicateurs[cle] for cle in DASHBOARD_INDICATORS}
