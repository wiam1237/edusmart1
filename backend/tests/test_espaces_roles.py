"""Séparation des espaces étudiant et administrateur, rapport du modèle, recherche des comptes,
et lecture des prédictions faites avant l'exclusion du niveau d'anglais."""

import json

import pytest
from conftest import ROOT, SAISIE, SAISIE_ANCIENNE, necessite_modele

from app.core.roles import UserRole
from app.models.prediction import Prediction


@pytest.fixture
def comptes(creer_compte, entetes):
    creer_compte("admin@edusmart.fr", role=UserRole.ADMIN, nom_complet="Admin Principal")
    etudiant = creer_compte("lina@edusmart.fr", nom_complet="Lina Benali")
    creer_compte("omar@edusmart.fr", nom_complet="Omar Idrissi", actif=False)
    return {"admin": entetes("admin@edusmart.fr"), "etudiant": entetes("lina@edusmart.fr"), "etudiant_id": etudiant.id}


# --- Rapport du modèle ----------------------------------------------------------------------------


def test_rapport_modele_sans_jeton_401(client) -> None:
    assert client.get("/api/admin/modele").status_code == 401


def test_rapport_modele_interdit_a_un_etudiant_403(client, comptes) -> None:
    reponse = client.get("/api/admin/modele", headers=comptes["etudiant"])
    assert reponse.status_code == 403
    assert reponse.json()["detail"] == "Accès réservé aux administrateurs."


@necessite_modele
def test_rapport_modele_lit_les_fichiers_json(client, comptes) -> None:
    reponse = client.get("/api/admin/modele", headers=comptes["admin"])
    assert reponse.status_code == 200
    corps = reponse.json()
    dossier = ROOT / "models"
    optimisation = json.loads((dossier / "optimisation_hyperparametres.json").read_text(encoding="utf-8"))
    final = json.loads((dossier / "modele_final.json").read_text(encoding="utf-8"))

    assert [m["nom"] for m in corps["modeles"]] == optimisation["choix"]["classement_rmse_cv"]
    assert len(corps["modeles"]) == 4
    for modele in corps["modeles"]:
        attendu = optimisation["modeles"][modele["nom"]]
        assert modele["mae"] == attendu["validation"]["mae"]
        assert modele["rmse"] == attendu["validation"]["rmse"]
        assert modele["r2"] == attendu["validation"]["r2"]
    retenus = [m for m in corps["modeles"] if m["retenu"]]
    assert [m["nom"] for m in retenus] == [final["nom_modele"]] == [corps["modele_choisi"]["nom"]]
    assert retenus[0]["mae"] == final["metriques_validation"]["mae"]
    assert corps["raison_du_choix"]["regle"] == optimisation["choix"]["regle"]
    assert [v["variable"] for v in corps["modele_choisi"]["variables"]] == [v["nom"] for v in final["variables"]]
    assert {"variable": "anglais", "libelle": "Niveau d'anglais",
            "raison": "exclue volontairement du modèle (VARIABLES_EXCLUES)"} in corps["variables_ecartees"]
    assert corps["limites"] and corps["importance"][0]["rang"] == 1


@necessite_modele
def test_le_modele_n_utilise_plus_le_niveau_d_anglais() -> None:
    final = json.loads((ROOT / "models" / "modele_final.json").read_text(encoding="utf-8"))
    assert "anglais" not in [v["nom"] for v in final["variables"]]


# --- Comptes : recherche et filtres -------------------------------------------------------------


def test_recherche_et_filtres_des_comptes(client, comptes) -> None:
    def emails(**params) -> list[str]:
        reponse = client.get("/api/admin/users", params=params, headers=comptes["admin"])
        assert reponse.status_code == 200
        return [u["email"] for u in reponse.json()["elements"]]

    assert emails(recherche="BENALI") == ["lina@edusmart.fr"]
    assert emails(recherche="omar@") == ["omar@edusmart.fr"]
    assert emails(actif="false") == ["omar@edusmart.fr"]
    assert emails(role="etudiant", actif="true") == ["lina@edusmart.fr"]
    assert emails(role="administrateur") == ["admin@edusmart.fr"]
    assert emails(recherche="%") == []  # caractère joker pris au pied de la lettre


def test_recherche_des_comptes_interdite_a_un_etudiant(client, comptes) -> None:
    assert client.get("/api/admin/users", params={"recherche": "a"}, headers=comptes["etudiant"]).status_code == 403


# --- Anciennes prédictions (avec le niveau d'anglais) ---------------------------------------------


@necessite_modele
def test_ancienne_prediction_lisible_sans_simulation(client, comptes, session_factory) -> None:
    h = comptes["etudiant"]
    # Une vraie prédiction, ramenée à l'état d'une prédiction de l'ancien modèle (saisie avec l'anglais).
    identifiant = client.post("/api/predictions", json=SAISIE, headers=h).json()["id"]
    with session_factory() as session:
        ancienne = session.get(Prediction, identifiant)
        ancienne.saisie = {k: float(v) for k, v in SAISIE_ANCIENNE.items()}
        ancienne.version_modele = "0" * 64
        session.commit()

    lue = client.get(f"/api/predictions/{identifiant}", headers=h)
    assert lue.status_code == 200
    assert lue.json()["saisie"]["anglais"] == 1.0
    assert client.get("/api/predictions/me", headers=h).json()["total"] == 1
    assert client.get(f"/api/predictions/{identifiant}/recommendations", headers=h).status_code == 200

    simulation = client.post("/api/recommendations/simulation",
                             json={"prediction_id": identifiant, "modifications": {"heures_etude": 3}}, headers=h)
    assert simulation.status_code == 409
    assert "ancien formulaire" in simulation.json()["detail"]

    # Une nouvelle prédiction refuse le champ retiré.
    refus = client.post("/api/predictions", json=SAISIE_ANCIENNE, headers=h)
    assert refus.status_code == 422
    assert client.post("/api/predictions", json=SAISIE, headers=h).status_code == 201
