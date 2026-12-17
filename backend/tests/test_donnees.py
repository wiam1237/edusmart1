"""Préparation des données et indicateurs, sur un petit jeu construit à la main."""

import numpy as np
import pandas as pd
import pytest
from conftest import jeu_artificiel

from src.data_processing.contract import NOM_JEU
from src.data_processing.pipeline import (
    CIBLE,
    COLONNES_EXPLICATIVES,
    executer_pipeline,
    groupes_de_notes,
    preparer,
)
from src.exploratory_analysis import DASHBOARD_INDICATORS
from src.exploratory_analysis.indicators import TRANCHES, calculer_indicateurs, repartition_niveaux_productivite


def test_les_trois_familles_de_la_problematique_sont_presentes() -> None:
    etape = preparer(jeu_artificiel()).rapport["etapes"]["exploration_validation"]["details"]
    for famille in ("comportementales", "academiques", "personnelles"):
        assert etape[f"colonnes_{famille}"]


def test_jeu_sale_compte_et_nettoye() -> None:
    jeu = jeu_artificiel(200).astype(object)
    jeu.loc[0, CIBLE] = None  # cible manquante : ligne écartée
    jeu.loc[1, CIBLE] = 140  # cible impossible : ligne écartée
    jeu.loc[2, "heures_etude"] = 30  # impossible : imputée
    jeu.loc[3, "presence"] = "beaucoup"  # non numérique : imputée
    jeu = pd.concat([jeu, jeu.iloc[[10]]], ignore_index=True)  # doublon : écarté
    jeux = preparer(jeu)
    etapes = jeux.rapport["etapes"]
    assert etapes["missing_values"]["lignes_ecartees"] == 1
    assert etapes["duplicates"]["lignes_ecartees"] == 1
    assert etapes["outliers"]["lignes_ecartees"] == 1
    assert etapes["outliers"]["details"]["valeurs_impossibles_par_colonne"] == {"heures_etude": 1, CIBLE: 1}
    assert etapes["missing_values"]["lignes_modifiees"] == 2
    assert len(jeux.jeu_nettoye) == 198
    assert not jeux.X_entrainement.isna().any().any() and not jeux.X_validation.isna().any().any()


def test_aucun_groupe_de_notes_des_deux_cotes() -> None:
    jeu = jeu_artificiel(300)
    jeu.loc[:40, ["sgpa_precedent", CIBLE]] = [2.5, 70.0]  # 41 réponses aux notes identiques
    jeux = preparer(jeu)
    entrainement = set(zip(jeux.X_entrainement_brut["sgpa_precedent"], jeux.y_entrainement))
    validation = set(zip(jeux.X_validation_brut["sgpa_precedent"], jeux.y_validation))
    assert not entrainement & validation
    assert groupes_de_notes(jeu).iloc[:41].nunique() == 1


def test_preprocesseur_ajuste_sur_l_entrainement_seul() -> None:
    jeux = preparer(jeu_artificiel())
    echelle = jeux.preprocesseur.named_transformers_["numerique"].named_steps["normalisation"]
    np.testing.assert_allclose(echelle.mean_, jeux.X_entrainement_brut.mean().to_numpy())


def test_execution_reproductible_sans_modifier_la_source(tmp_path) -> None:
    brut = tmp_path / "raw"
    brut.mkdir()
    jeu_artificiel().to_csv(brut / NOM_JEU, index=False)
    avant = (brut / NOM_JEU).read_bytes()
    for nom in ("a", "b"):
        executer_pipeline(brut, tmp_path / nom, tmp_path / nom)
    assert (brut / NOM_JEU).read_bytes() == avant
    for fichier in ("X_train.csv", "y_train.csv", "groupes_train.csv", "X_validation.csv", "jeu_nettoye.csv"):
        assert (tmp_path / "a" / fichier).read_bytes() == (tmp_path / "b" / fichier).read_bytes()


def test_erreurs_claires(tmp_path) -> None:
    with pytest.raises(FileNotFoundError, match=NOM_JEU):
        executer_pipeline(tmp_path, tmp_path, tmp_path)
    with pytest.raises(ValueError, match="presence"):
        preparer(jeu_artificiel().drop(columns="presence"))


def test_indicateurs_cles_et_tranches_completes() -> None:
    jeu = jeu_artificiel(300)
    indicateurs = calculer_indicateurs(jeu)
    assert tuple(indicateurs) == DASHBOARD_INDICATORS
    assert indicateurs["nombre_etudiants_analyses"] == 300
    for variable in TRANCHES:  # chaque étudiant est dans une tranche et une seule
        assert sum(t["effectif"] for t in indicateurs["score_par_tranche"][variable]) == 300
    facteurs = [f["variable"] for f in indicateurs["facteurs_les_plus_associes"]]
    assert facteurs[0] == "sgpa_precedent" and CIBLE not in facteurs


def test_niveaux_aux_seuils() -> None:
    niveaux = repartition_niveaux_productivite(pd.DataFrame({CIBLE: [69.99, 70, 89.99, 90]}))["niveaux"]
    assert [n["effectif"] for n in niveaux] == [1, 2, 1]


def test_colonnes_sensibles_absentes() -> None:
    interdites = {"genre", "sante", "handicap", "revenu", "relation", "cgpa", "bourse", "probation"}
    assert not interdites & set(COLONNES_EXPLICATIVES)
