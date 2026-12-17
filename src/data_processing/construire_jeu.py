"""Construit ``EduSmart_dataset.csv`` à partir du fichier Excel original de Mendeley.

À lancer seulement pour refaire le fichier (``EduSmart_dataset.csv`` est déjà fourni) :

    python -m src.data_processing.construire_jeu chemin/Students_Performance_data_set.xlsx

Nettoyage, avec le nombre de lignes restantes à chaque étape (1 194 au départ) :

1. CGPA inférieur à 1 retiré : surtout des étudiants du 1er semestre, sans note (1 153) ;
2. couple SGPA 2,68 / CGPA 3,15 retiré : 140 réponses strictement identiques sur ces deux
   notes, ce qui ressemble à un remplissage automatique (1 013) ;
3. presque-doublons retirés : mêmes notes, crédits, semestre, genre, âge et années (1 007).

Colonnes écartées : santé, handicap, situation relationnelle, revenu et genre (données
sensibles), bourse au mérite et probation (conséquences des notes, donc fuite de la cible).
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from src.data_processing.contract import NOM_JEU, raw_directory

NOMS = {
    "University Admission year": "annee_admission",
    "Gender": "genre",
    "Age": "age",
    "H.S.C passing year": "annee_bac",
    "Current Semester": "semestre",
    "How many hour do you study daily?": "heures_etude",
    "How many times do you seat for study in a day?": "sessions_etude",
    "What is your preferable learning mode?": "mode",
    "Do you have personal Computer?": "ordinateur",
    "How many hour do you spent daily in social media?": "heures_reseaux",
    "Status of your English language proficiency": "anglais",
    "Average attendance on class": "presence",
    "Do you attend in teacher consultancy for any kind of academical problems?": "suivi_enseignant",
    "How many hour do you spent daily on your skill development?": "heures_competences",
    "Are you engaged with any co-curriculum activities?": "activites",
    "What was your previous SGPA?": "sgpa_precedent",
    "What is your current CGPA?": "cgpa",
    "How many Credit did you have completed?": "credits",
}
COLONNES_FINALES = [
    "heures_etude", "sessions_etude", "heures_reseaux", "heures_competences", "presence",
    "suivi_enseignant", "activites", "en_ligne", "age", "semestre", "credits", "anglais",
    "ordinateur", "sgpa_precedent", "productivity_score",
]
CLE_DOUBLON = ["sgpa_precedent", "cgpa", "credits", "semestre", "genre", "age", "annee_admission", "annee_bac"]


def construire(brut: pd.DataFrame) -> pd.DataFrame:
    """Nettoie l'enquête originale et renvoie les 15 colonnes du projet."""
    absentes = [c for c in NOMS if c not in brut.columns]
    if absentes:
        raise ValueError(f"Colonnes absentes du fichier original : {', '.join(absentes)}")
    d = brut.rename(columns=NOMS)[list(NOMS.values())].copy()
    d["presence"] = pd.to_numeric(d["presence"].replace("94-98", 96))
    d = d[d["cgpa"] >= 1]
    d = d[~((d["sgpa_precedent"] == 2.68) & (d["cgpa"] == 3.15))]
    d = d.drop_duplicates(CLE_DOUBLON)
    d["productivity_score"] = d["cgpa"] * 25
    d["en_ligne"] = (d["mode"] == "Online").astype(int)
    for colonne in ("ordinateur", "suivi_enseignant", "activites"):
        d[colonne] = (d[colonne] == "Yes").astype(int)
    d["anglais"] = d["anglais"].map({"Basic": 0, "Intermediate": 1, "Advance": 2})
    return d[COLONNES_FINALES].reset_index(drop=True)


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Refait EduSmart_dataset.csv depuis l'Excel original.")
    parser.add_argument("excel", type=Path)
    parser.add_argument("--sortie", type=Path, default=None)
    args = parser.parse_args(arguments)
    sortie = args.sortie or raw_directory() / NOM_JEU
    jeu = construire(pd.read_excel(args.excel))
    jeu.to_csv(sortie, index=False)
    print(f"{len(jeu)} étudiants, {jeu.shape[1]} colonnes : {sortie}")


if __name__ == "__main__":
    main()
