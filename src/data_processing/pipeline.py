"""Pipeline de préparation des données, dans l'ordre de ``PIPELINE_STEPS``.

Point d'entrée : ``python -m src.data_processing.pipeline`` depuis la racine du dépôt.
Lit ``data/raw/EduSmart_dataset.csv`` sans le modifier ; écrit ``data/processed/`` et
``models/preprocesseur.joblib`` (ignorés par Git).

Prévention des fuites de données
--------------------------------
- Imputation et normalisation apprennent des statistiques : elles sont ajustées sur
  l'entraînement seul.
- Des étudiants qui déclarent exactement les mêmes notes (``sgpa_precedent`` et cible) sont
  peut-être la même personne ou des réponses copiées. Ils forment un **groupe**, toujours
  placé du même côté de la séparation et du même côté dans la validation croisée. Sans
  cela, les scores seraient gonflés.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from src.data_processing.contract import (
    EXPECTED_RAW_FILES,
    NOM_JEU,
    PIPELINE_STEPS,
    VARIABLES_EXCLUES,
    processed_directory,
    raw_directory,
)
from src.paths import project_root

# --- Colonnes ------------------------------------------------------------------

CIBLE = "productivity_score"
COLONNE_NOTE_PRECEDENTE = "sgpa_precedent"

# Les trois familles de la problématique.
COLONNES_COMPORTEMENTALES = (
    "heures_etude", "sessions_etude", "heures_reseaux", "heures_competences", "activites", "en_ligne",
)
COLONNES_ACADEMIQUES = ("presence", "suivi_enseignant", "semestre", "credits", "sgpa_precedent")
COLONNES_PERSONNELLES = ("age", "anglais", "ordinateur")
# Toutes les colonnes explicatives du fichier source : un fichier importé doit les avoir toutes.
COLONNES_DU_FICHIER = COLONNES_COMPORTEMENTALES + COLONNES_ACADEMIQUES + COLONNES_PERSONNELLES
# Celles que voient le modèle et les indicateurs : le fichier moins ``VARIABLES_EXCLUES``.
COLONNES_EXPLICATIVES = tuple(c for c in COLONNES_DU_FICHIER if c not in VARIABLES_EXCLUES)

# Bornes physiques ou de définition, incluses.
BORNES_VALIDES: dict[str, tuple[float, float]] = {
    "heures_etude": (0, 24),
    "sessions_etude": (0, 24),
    "heures_reseaux": (0, 24),
    "heures_competences": (0, 24),
    "activites": (0, 1),
    "en_ligne": (0, 1),
    "presence": (0, 100),
    "suivi_enseignant": (0, 1),
    "semestre": (1, 24),
    "credits": (0, 200),
    "sgpa_precedent": (0, 4),
    "age": (15, 60),
    "anglais": (0, 2),
    "ordinateur": (0, 1),
    CIBLE: (0, 100),
}
# Variables à valeurs entières (pas du formulaire).
COLONNES_ENTIERES = (
    "sessions_etude", "activites", "en_ligne", "suivi_enseignant", "semestre", "credits", "age", "anglais",
    "ordinateur",
)

TAILLE_VALIDATION = 0.2
RANDOM_STATE = 42
NOM_PREPROCESSEUR = "preprocesseur.joblib"
NOM_RAPPORT = "rapport_preparation.json"
NOM_JEU_NETTOYE = "jeu_nettoye.csv"

DESCRIPTIONS_ETAPES = {
    "import_dataset": f"Lecture de {NOM_JEU}.",
    "exploration_validation": "Contrôle des colonnes attendues ; une valeur non numérique devient manquante.",
    "missing_values": "Ligne sans cible écartée ; autre valeur manquante imputée par la médiane de l'entraînement.",
    "duplicates": "Lignes strictement identiques écartées (la première est gardée).",
    "outliers": "Valeur hors de ses bornes remplacée par une valeur manquante ; ligne écartée si c'est la cible. "
                "Valeurs aberrantes au sens de l'IQR comptées, jamais supprimées.",
    "categorical_encoding": "Déjà faite dans le fichier source : oui/non en 1/0. Contrôle des modalités par les "
                            "bornes. Les colonnes de VARIABLES_EXCLUES (niveau d'anglais) sont lues mais écartées.",
    "numeric_normalization": "Standardisation apprise sur l'entraînement, si elle est activée.",
    "train_evaluation_split": "Séparation 80/20 par groupe d'étudiants aux notes identiques.",
    "store_processed": "Écriture des jeux préparés, du rapport et du préprocesseur.",
}


@dataclass(frozen=True)
class JeuxPrepares:
    """Résultat de la préparation, avant écriture sur disque."""

    X_entrainement: pd.DataFrame
    y_entrainement: pd.Series
    X_validation: pd.DataFrame
    y_validation: pd.Series
    groupes_entrainement: pd.Series
    preprocesseur: ColumnTransformer
    rapport: dict[str, Any]
    # Mêmes lignes, avant imputation et normalisation : le modèle final s'ajuste dessus.
    X_entrainement_brut: pd.DataFrame
    X_validation_brut: pd.DataFrame
    # Toutes les lignes nettoyées, en unités d'origine : source des indicateurs du tableau de bord.
    jeu_nettoye: pd.DataFrame


def construire_preprocesseur(
    normaliser: bool = True, colonnes: tuple[str, ...] | list[str] = COLONNES_EXPLICATIVES
) -> ColumnTransformer:
    """ColumnTransformer non ajusté : imputation par la médiane, normalisation optionnelle."""
    inconnues = sorted(set(colonnes) - set(COLONNES_EXPLICATIVES))
    if inconnues:
        raise ValueError(f"Variables inconnues du pipeline : {', '.join(inconnues)}")
    if not colonnes:
        raise ValueError("Aucune variable explicative à transformer.")
    numerique = Pipeline([
        ("imputation", SimpleImputer(strategy="median")),
        ("normalisation", StandardScaler() if normaliser else "passthrough"),
    ])
    return ColumnTransformer(
        [("numerique", numerique, list(colonnes))], remainder="drop", verbose_feature_names_out=False
    ).set_output(transform="pandas")


def groupes_de_notes(df: pd.DataFrame) -> pd.Series:
    """Numéro de groupe : les étudiants aux notes strictement identiques partagent le même."""
    return df.groupby([COLONNE_NOTE_PRECEDENTE, CIBLE], dropna=False).ngroup().rename("groupe")


def _compter_iqr(df: pd.DataFrame) -> dict[str, int]:
    comptes = {}
    for c in df.columns:
        q1, q3 = df[c].quantile([0.25, 0.75])
        ecart = q3 - q1
        n = int((~df[c].between(q1 - 1.5 * ecart, q3 + 1.5 * ecart) & df[c].notna()).sum())
        if n:
            comptes[c] = n
    return comptes


def preparer(
    jeu: pd.DataFrame,
    normaliser: bool = True,
    taille_validation: float = TAILLE_VALIDATION,
    random_state: int = RANDOM_STATE,
) -> JeuxPrepares:
    """Prépare les jeux sans lire ni écrire de fichier. Le DataFrame reçu n'est pas modifié."""
    if not 0 < taille_validation < 1:
        raise ValueError("taille_validation doit être strictement comprise entre 0 et 1.")
    etapes: dict[str, dict[str, Any]] = {
        nom: {"description": DESCRIPTIONS_ETAPES[nom], "lignes_modifiees": 0, "lignes_ecartees": 0, "details": {}}
        for nom in PIPELINE_STEPS
    }
    etapes["import_dataset"]["details"] = {"lignes_lues": len(jeu)}

    colonnes = [*COLONNES_EXPLICATIVES, CIBLE]
    absentes = [c for c in [*COLONNES_DU_FICHIER, CIBLE] if c not in jeu.columns]
    if absentes:
        raise ValueError(f"Colonnes absentes de {NOM_JEU} : {', '.join(absentes)}")
    df = jeu[colonnes].apply(pd.to_numeric, errors="coerce").astype(float)
    non_numeriques = df.isna() & jeu[colonnes].notna()
    etapes["exploration_validation"].update(
        lignes_modifiees=int(non_numeriques.any(axis=1).sum()),
        details={
            "colonnes_comportementales": [c for c in COLONNES_COMPORTEMENTALES if c in colonnes],
            "colonnes_academiques": [c for c in COLONNES_ACADEMIQUES if c in colonnes],
            "colonnes_personnelles": [c for c in COLONNES_PERSONNELLES if c in colonnes],
            "colonnes_exclues": list(VARIABLES_EXCLUES),
            "colonnes_inattendues": sorted(set(jeu.columns) - {*COLONNES_DU_FICHIER, CIBLE}),
        },
    )

    sans_cible = df[CIBLE].isna()
    df = df.loc[~sans_cible]

    doublons = df.duplicated(keep="first")
    df = df.loc[~doublons]
    etapes["duplicates"]["lignes_ecartees"] = int(doublons.sum())

    impossible = pd.DataFrame(
        {c: df[c].notna() & ~df[c].between(*BORNES_VALIDES[c]) for c in colonnes}, index=df.index
    )
    cible_impossible = impossible[CIBLE]
    etapes["outliers"].update(
        lignes_ecartees=int(cible_impossible.sum()),
        lignes_modifiees=int(impossible[list(COLONNES_EXPLICATIVES)].any(axis=1).sum()),
        details={"valeurs_impossibles_par_colonne": {c: int(n) for c, n in impossible.sum().items() if n}},
    )
    df = df.mask(impossible).loc[~cible_impossible]
    etapes["outliers"]["details"]["valeurs_aberrantes_iqr_gardees"] = _compter_iqr(df)

    etapes["missing_values"].update(
        lignes_ecartees=int(sans_cible.sum()),
        lignes_modifiees=int(df.isna().any(axis=1).sum()),
        details={"valeurs_manquantes_par_colonne": {c: int(n) for c, n in df.isna().sum().items() if n}},
    )

    groupes = groupes_de_notes(df)
    if groupes.nunique() < 10:
        raise ValueError("Trop peu de notes différentes pour séparer entraînement et validation.")
    separation = GroupShuffleSplit(n_splits=1, test_size=taille_validation, random_state=random_state)
    idx_ent, idx_val = next(separation.split(df, groups=groupes))
    X, y = df[list(COLONNES_EXPLICATIVES)], df[CIBLE]
    X_ent, X_val, y_ent, y_val = X.iloc[idx_ent], X.iloc[idx_val], y.iloc[idx_ent], y.iloc[idx_val]
    etapes["train_evaluation_split"]["details"] = {
        "lignes": {"entrainement": len(X_ent), "validation": len(X_val)},
        "groupes": int(groupes.nunique()),
        "taille_validation": taille_validation,
        "random_state": random_state,
        "moyenne_cible": {"entrainement": round(float(y_ent.mean()), 3), "validation": round(float(y_val.mean()), 3)},
    }

    preprocesseur = construire_preprocesseur(normaliser).fit(X_ent)
    imputeur = preprocesseur.named_transformers_["numerique"].named_steps["imputation"]
    etapes["missing_values"]["details"]["medianes_apprises"] = {
        c: round(float(v), 4) for c, v in zip(COLONNES_EXPLICATIVES, imputeur.statistics_)
    }
    etapes["numeric_normalization"].update(
        lignes_modifiees=len(df) if normaliser else 0,
        details={"active": normaliser, "justification": (
            "Rend les coefficients de la régression linéaire comparables ; sans effet sur les modèles à base d'arbres."
        )},
    )
    sortie_ent, sortie_val = preprocesseur.transform(X_ent), preprocesseur.transform(X_val)
    rapport = {
        "parametres": {
            "normaliser": normaliser,
            "taille_validation": taille_validation,
            "random_state": random_state,
            "version_scikit_learn": sklearn.__version__,
        },
        "ordre_des_etapes": list(PIPELINE_STEPS),
        "etapes": etapes,
        "colonnes_sortie": list(sortie_ent.columns),
        "dimensions": {"X_entrainement": list(sortie_ent.shape), "X_validation": list(sortie_val.shape)},
        "limites": [
            "Réponses déclarées par les étudiants, non mesurées.",
            "Une seule université privée (Bangladesh), filière informatique.",
            "La cible est la moyenne générale (CGPA) ramenée sur 100 : une productivité académique. Elle "
            "contient sans doute en partie la note du semestre précédent.",
            "Sommeil, stress et concentration sont absents du fichier : ils sont saisis dans la plateforme.",
        ],
    }
    return JeuxPrepares(
        X_entrainement=sortie_ent.reset_index(drop=True),
        y_entrainement=y_ent.reset_index(drop=True),
        X_validation=sortie_val.reset_index(drop=True),
        y_validation=y_val.reset_index(drop=True),
        groupes_entrainement=groupes.iloc[idx_ent].reset_index(drop=True),
        preprocesseur=preprocesseur,
        rapport=rapport,
        X_entrainement_brut=X_ent.reset_index(drop=True),
        X_validation_brut=X_val.reset_index(drop=True),
        jeu_nettoye=df.reset_index(drop=True),
    )


def lire_jeu(dossier_brut: Path | None = None) -> pd.DataFrame:
    """Lit le fichier source, ou explique où le déposer."""
    dossier = Path(dossier_brut) if dossier_brut is not None else raw_directory()
    absents = [nom for nom in EXPECTED_RAW_FILES if not (dossier / nom).is_file()]
    if absents:
        raise FileNotFoundError(f"Fichier absent de {dossier} : {', '.join(absents)} (voir data/README.md)")
    return pd.read_csv(dossier / NOM_JEU)


def executer_pipeline(
    dossier_brut: Path | None = None,
    dossier_prepare: Path | None = None,
    dossier_modeles: Path | None = None,
    normaliser: bool = True,
    taille_validation: float = TAILLE_VALIDATION,
    random_state: int = RANDOM_STATE,
) -> dict[str, Any]:
    """Lit le jeu source, le prépare, écrit data/processed et models, renvoie le rapport."""
    dossier_prepare = dossier_prepare or processed_directory()
    dossier_modeles = dossier_modeles or project_root() / "models"
    jeux = preparer(lire_jeu(dossier_brut), normaliser, taille_validation, random_state)

    dossier_prepare.mkdir(parents=True, exist_ok=True)
    dossier_modeles.mkdir(parents=True, exist_ok=True)
    fichiers = {
        "X_train.csv": jeux.X_entrainement,
        "y_train.csv": jeux.y_entrainement.to_frame(CIBLE),
        "groupes_train.csv": jeux.groupes_entrainement.to_frame("groupe"),
        "X_validation.csv": jeux.X_validation,
        "y_validation.csv": jeux.y_validation.to_frame(CIBLE),
        NOM_JEU_NETTOYE: jeux.jeu_nettoye,
    }
    for nom, df in fichiers.items():
        df.to_csv(dossier_prepare / nom, index=False)
    joblib.dump(jeux.preprocesseur, dossier_modeles / NOM_PREPROCESSEUR)
    rapport = jeux.rapport
    rapport["etapes"]["store_processed"]["details"] = {"fichiers": {nom: len(df) for nom, df in fichiers.items()}}
    (dossier_prepare / NOM_RAPPORT).write_text(json.dumps(rapport, ensure_ascii=False, indent=2), encoding="utf-8")
    return rapport


def _resume(rapport: dict[str, Any]) -> str:
    lignes = [
        f"{nom:<26} modifiées {rapport['etapes'][nom]['lignes_modifiees']:>5}  "
        f"écartées {rapport['etapes'][nom]['lignes_ecartees']:>4}"
        for nom in rapport["ordre_des_etapes"]
    ]
    return "\n".join([*lignes, f"Dimensions : {rapport['dimensions']}"])


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Prépare les données EduSmart (data/raw -> data/processed).")
    parser.add_argument("--sans-normalisation", action="store_true", help="Garder les unités d'origine.")
    parser.add_argument("--taille-validation", type=float, default=TAILLE_VALIDATION)
    parser.add_argument("--random-state", type=int, default=RANDOM_STATE)
    args = parser.parse_args(arguments)
    print(_resume(executer_pipeline(
        normaliser=not args.sans_normalisation, taille_validation=args.taille_validation,
        random_state=args.random_state,
    )))


if __name__ == "__main__":
    main()
