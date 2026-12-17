"""Chaîne complète du Machine Learning sur un petit projet temporaire : comparaison,
sélection, optimisation, modèle final et SHAP, pour un modèle linéaire et une forêt."""

import json
import shutil

import numpy as np
import pandas as pd
import pytest
from conftest import ROOT, jeu_artificiel, necessite_modele
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.tree import DecisionTreeRegressor
from xgboost import XGBRegressor

from src.data_processing.contract import NOM_JEU
from src.data_processing.pipeline import executer_pipeline
from src.explainability import shap_explainer
from src.machine_learning import model_store
from src.machine_learning.registry import CANDIDATE_MODELS
from src.machine_learning.selection import SOCLE_COMPORTEMENTAL, executer_selection
from src.machine_learning.training import (
    CONTRAINTES_MONOTONES,
    charger_donnees_preparees,
    comparer_modeles,
    contraindre,
    plis_par_groupes,
)
from src.machine_learning.tuning import Recherche, choisir_meilleur, construire_recherches, executer_optimisation

MODELES = {
    "linear_regression": LinearRegression(),
    "decision_tree_regressor": DecisionTreeRegressor(min_samples_leaf=10, random_state=0),
    "random_forest_regressor": RandomForestRegressor(n_estimators=15, min_samples_leaf=5, random_state=0),
    "xgboost_regressor": XGBRegressor(n_estimators=20, max_depth=2, n_jobs=1, random_state=0),
}
RECHERCHES = {
    "linear_regression": Recherche(LinearRegression(), {"fit_intercept": [True]}),
    "decision_tree_regressor": Recherche(DecisionTreeRegressor(random_state=0), {"max_depth": [3]}),
    "random_forest_regressor": Recherche(
        RandomForestRegressor(n_estimators=300, random_state=42, n_jobs=1), {"min_samples_leaf": [5]}),
    "xgboost_regressor": Recherche(XGBRegressor(n_estimators=10, n_jobs=1), {"max_depth": [2]}),
}


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    """Projet préparé, comparé, sélectionné et optimisé (cible linéaire : la régression est choisie)."""
    racine = tmp_path_factory.mktemp("projet")
    (racine / "raw").mkdir()
    jeu_artificiel(260).to_csv(racine / "raw" / NOM_JEU, index=False)
    executer_pipeline(racine / "raw", racine / "processed", racine / "models")
    comparer_modeles(racine / "processed", racine / "models", modeles=MODELES)
    executer_selection(racine / "processed", racine / "models", modeles=MODELES, repetitions=1)
    executer_optimisation(racine / "processed", racine / "models", recherches=RECHERCHES)
    return racine


@pytest.fixture(scope="module", params=["linear_regression", "random_forest_regressor"])
def projet(request, base, tmp_path_factory):
    """Copie de ``base`` avec le modèle final et SHAP construits pour le modèle demandé."""
    racine = tmp_path_factory.mktemp(request.param) / "p"
    shutil.copytree(base, racine)
    chemin = racine / "models" / "optimisation_hyperparametres.json"
    rapport = json.loads(chemin.read_text(encoding="utf-8"))
    rapport["choix"]["modele_choisi"] = request.param
    chemin.write_text(json.dumps(rapport), encoding="utf-8")
    model_store.executer(racine / "raw", racine / "models")
    shap_explainer.executer(racine / "raw", racine / "models")
    return racine


def _saisie(projet) -> dict[str, float]:
    return dict(model_store.charger_metadonnees(projet / "models")["exemple_de_controle"]["saisie"])


# --- Comparaison, sélection, optimisation --------------------------------------------------------


def test_comparaison_des_quatre_modeles_et_de_la_moyenne(base) -> None:
    tableau = json.loads((base / "models" / "comparaison_modeles.json").read_text(encoding="utf-8"))
    assert set(tableau["modeles"]) == set(CANDIDATE_MODELS) == set(tableau["classement"])
    for resultat in [*tableau["modeles"].values(), *tableau["reference"].values()]:
        assert set(resultat["validation"]) == {"mae", "mse", "rmse", "r2"}
        assert len(resultat["validation_croisee"]["par_pli"]) == 5
    meilleur = tableau["modeles"][tableau["classement"][0]]["validation_croisee"]["moyenne"]["rmse"]
    assert meilleur < tableau["reference"]["moyenne_constante"]["validation_croisee"]["moyenne"]["rmse"]
    sans_note = tableau["sans_note_precedente"]["modeles"]
    assert all(sans_note[n]["validation"]["r2"] < tableau["modeles"][n]["validation"]["r2"] for n in CANDIDATE_MODELS)


def test_plis_sans_groupe_partage(base) -> None:
    donnees = charger_donnees_preparees(base / "processed")
    for ajust, evalue in plis_par_groupes().split(donnees.X_entrainement, groups=donnees.groupes):
        assert not set(donnees.groupes.iloc[ajust]) & set(donnees.groupes.iloc[evalue])


def test_contraintes_posees_et_respectees(base) -> None:
    donnees = charger_donnees_preparees(base / "processed")
    colonnes = list(donnees.X_entrainement.columns)
    assert contraindre(LinearRegression(), colonnes).get_params() == LinearRegression().get_params()
    for nom in ("random_forest_regressor", "xgboost_regressor"):
        modele = contraindre(MODELES[nom], colonnes).fit(donnees.X_entrainement, donnees.y_entrainement)
        for variable, sens in CONTRAINTES_MONOTONES.items():
            bas, haut = donnees.X_validation.copy(), donnees.X_validation.copy()
            bas[variable], haut[variable] = -2.0, 2.0
            assert (sens * (modele.predict(haut) - modele.predict(bas)) >= -1e-4).all(), (nom, variable)


def test_selection_garde_le_socle_et_explique(base) -> None:
    rapport = json.loads((base / "models" / "selection_variables.json").read_text(encoding="utf-8"))
    assert set(SOCLE_COMPORTEMENTAL) <= set(rapport["variables_retenues"])
    assert "sgpa_precedent" in rapport["variables_retenues"]
    assert all(ligne["raison"] for ligne in rapport["tableau"])


def test_grilles_du_projet_valides() -> None:
    for nom, recherche in construire_recherches().items():
        assert set(recherche.grille) <= set(recherche.estimateur.get_params()), nom


def test_regle_de_choix_prefere_le_plus_simple_a_egalite() -> None:
    def r(moyenne, ecart=0.5):
        return {"rmse_cv_moyenne": moyenne, "rmse_cv_ecart_type": ecart}

    resultats = {"linear_regression": r(8.1), "decision_tree_regressor": r(7.1), "random_forest_regressor": r(6.2),
                 "xgboost_regressor": r(6.1)}
    choix = choisir_meilleur(resultats)
    assert choix["meilleure_rmse_cv"] == "xgboost_regressor"
    assert choix["modele_choisi"] == "random_forest_regressor"


# --- Modèle final ----------------------------------------------------------------------------------


def test_modele_recharge_predit_a_l_identique(projet) -> None:
    meta = model_store.charger_metadonnees(projet / "models")
    assert model_store.predire_un_etudiant(_saisie(projet), projet / "models") == meta["exemple_de_controle"]["score"]


@pytest.mark.parametrize(("modification", "champ"), [
    ({"presence": 101}, "presence"), ({"heures_etude": "deux"}, "heures_etude"), ({"heures_etude": True}, "heures_etude"),
    ({"presence": float("nan")}, "presence"), ({"humeur": 3}, "humeur"),
])
def test_saisie_invalide_refusee(projet, modification, champ) -> None:
    with pytest.raises(model_store.SaisieInvalide) as erreur:
        model_store.predire_un_etudiant({**_saisie(projet), **modification}, projet / "models")
    assert set(erreur.value.erreurs) == {champ}


def test_fichier_ou_version_differents_refuses(projet, tmp_path) -> None:
    shutil.copytree(projet / "models", tmp_path / "m")
    meta = tmp_path / "m" / "modele_final.json"
    contenu = json.loads(meta.read_text(encoding="utf-8"))
    meta.write_text(json.dumps({**contenu, "versions": {**contenu["versions"], "scikit-learn": "0.1"}}), encoding="utf-8")
    with pytest.raises(model_store.ModeleIncompatible, match="scikit-learn"):
        model_store.charger_modele(tmp_path / "m")
    meta.write_text(json.dumps(contenu), encoding="utf-8")
    (tmp_path / "m" / "modele_final.joblib").write_bytes(b"autre")
    with pytest.raises(model_store.ModeleIncompatible, match="empreinte"):
        model_store.charger_modele(tmp_path / "m")


# --- SHAP ------------------------------------------------------------------------------------------


def test_additivite_tri_et_phrases(projet) -> None:
    jeu = pd.read_csv(projet / "raw" / NOM_JEU)
    variables = list(_saisie(projet))
    for _, ligne in jeu.sample(10, random_state=1).iterrows():
        saisie = {v: float(ligne[v]) for v in variables}
        e = shap_explainer.expliquer_un_etudiant(saisie, projet / "models")
        contributions = [c["contribution"] for c in e["contributions"]]
        assert e["valeur_de_base"] + sum(contributions) == pytest.approx(e["score_brut"], abs=1e-2)
        assert e["score_predit"] == model_store.predire_un_etudiant(saisie, projet / "models")
        assert [abs(c) for c in contributions] == sorted(map(abs, contributions), reverse=True)
        assert all(c["explication"].endswith(".") for c in e["contributions"])
        json.dumps(e, allow_nan=False)


def test_importance_globale(projet) -> None:
    importance = json.loads((projet / "models" / "shap_importance_globale.json").read_text(encoding="utf-8"))
    parts = [v["part_pourcent"] for v in importance["variables"]]
    assert parts == sorted(parts, reverse=True) and np.isclose(sum(parts), 100)
    assert importance["variables"][0]["variable"] == "sgpa_precedent"


def test_reference_d_un_autre_modele_refusee(projet, tmp_path) -> None:
    shutil.copytree(projet / "models", tmp_path / "m")
    chemin = tmp_path / "m" / "shap_reference.json"
    reference = json.loads(chemin.read_text(encoding="utf-8"))
    reference["fichier_modele"]["sha256"] = "0" * 64
    chemin.write_text(json.dumps(reference), encoding="utf-8")
    with pytest.raises(model_store.ModeleIncompatible):
        shap_explainer.expliquer_un_etudiant(_saisie(projet), tmp_path / "m")


def test_valeurs_lisibles() -> None:
    assert shap_explainer.afficher_valeur("anglais", 1, "") == "intermédiaire"
    assert shap_explainer.afficher_valeur("sgpa_precedent", 2.8, "/4") == "2,8/4"
    assert shap_explainer.afficher_valeur("heures_etude", 2.0, "h") == "2 h"


@necessite_modele
def test_modele_du_projet_mieux_que_la_moyenne() -> None:
    meta = model_store.charger_metadonnees(ROOT / "models")
    assert 0.5 < meta["metriques_validation"]["r2"] < 0.95  # vraies données : ni inutile, ni « parfait »
    assert set(SOCLE_COMPORTEMENTAL) <= {v["nom"] for v in meta["variables"]}
