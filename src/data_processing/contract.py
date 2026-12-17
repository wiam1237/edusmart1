"""Contrat du fichier source et des étapes de préparation.

Source : « Students Academic Performance Evaluation Dataset » (Mendeley Data,
DOI 10.17632/dc3797vf3t.1, CC BY 4.0), enquête auprès d'étudiants en informatique.
``EduSmart_dataset.csv`` en est la version nettoyée, produite par
``src/data_processing/construire_jeu.py``. Il est déposé à la main dans data/raw.
"""

import os
from pathlib import Path

from src.paths import project_root

# Réentraînement manuel sur un fichier importé par l'administrateur :
#   EDUSMART_DOSSIER_BRUT=data/imports/0001 python -m src.data_processing.pipeline
# (chemin absolu ou relatif à la racine du dépôt). Sans la variable : data/raw.
VARIABLE_DOSSIER_BRUT = "EDUSMART_DOSSIER_BRUT"

# Colonnes gardées dans le fichier source (et exigées à l'import), mais écartées du modèle,
# du formulaire et des facteurs du tableau de bord. « anglais » : niveau d'anglais déclaré,
# retiré car il n'a pas de sens pour les étudiants qui utilisent la plateforme.
VARIABLES_EXCLUES: tuple[str, ...] = ("anglais",)

NOM_JEU = "EduSmart_dataset.csv"
EXPECTED_RAW_FILES = (NOM_JEU,)

PIPELINE_STEPS = (
    "import_dataset",
    "exploration_validation",
    "missing_values",
    "duplicates",
    "outliers",
    "categorical_encoding",
    "numeric_normalization",
    "train_evaluation_split",
    "store_processed",
)


def raw_directory() -> Path:
    """Dossier du jeu déposé à la main (lecture seule), ou celui de ``EDUSMART_DOSSIER_BRUT``."""
    choisi = os.environ.get(VARIABLE_DOSSIER_BRUT, "").strip()
    if choisi:
        chemin = Path(choisi)
        return chemin if chemin.is_absolute() else project_root() / chemin
    return project_root() / "data" / "raw"


def processed_directory() -> Path:
    """Dossier des jeux préparés écrits par le pipeline."""
    return project_root() / "data" / "processed"


def inspect_raw_files() -> dict[str, bool]:
    """Indique, pour chaque fichier attendu, s'il est réellement présent."""
    directory = raw_directory()
    return {name: (directory / name).is_file() for name in EXPECTED_RAW_FILES}
