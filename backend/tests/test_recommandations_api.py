"""Recommandations dans l'API : prédiction, route par identifiant, simulation « et si… »."""

import pytest
from conftest import SAISIE as EXEMPLE
from conftest import necessite_modele

from app.models.prediction import Prediction
from app.services import prediction as service
from src.recommendations.engine import MENTION, MENTION_SIMULATION

pytestmark = necessite_modele

@pytest.fixture
def alice(creer_compte, entetes):
    creer_compte("alice@edusmart.fr")
    return entetes("alice@edusmart.fr")


@pytest.fixture
def bruno(creer_compte, entetes):
    creer_compte("bruno@edusmart.fr")
    return entetes("bruno@edusmart.fr")


def _predire(client, en_tetes, saisie=EXEMPLE) -> dict:
    reponse = client.post("/api/predictions", json=saisie, headers=en_tetes)
    assert reponse.status_code == 201, reponse.text
    return reponse.json()


def _simuler(client, en_tetes, **corps):
    return client.post("/api/recommendations/simulation", json=corps, headers=en_tetes)


# --- Prédiction et route par identifiant ------------------------------------------------------


def test_prediction_renvoie_et_enregistre_les_recommandations(client, alice, session_factory) -> None:
    corps = _predire(client, alice)
    recommandations = corps["recommandations"]
    assert 1 <= len(recommandations["recommandations"]) <= 3
    assert recommandations["recommandations"][0]["regle"] == "STRESS_APAISE"
    assert all(r["mention"] == MENTION for r in recommandations["recommandations"])
    with session_factory() as session:
        assert session.get(Prediction, corps["id"]).recommandations == recommandations


def test_route_recommandations_par_identifiant(client, alice) -> None:
    corps = _predire(client, alice)
    reponse = client.get(f"/api/predictions/{corps['id']}/recommendations", headers=alice)
    assert reponse.status_code == 200
    assert reponse.json() == corps["recommandations"]


def test_route_recommandations_isolee_par_proprietaire(client, alice, bruno, creer_compte, entetes) -> None:
    from app.core.roles import UserRole

    identifiant = _predire(client, alice)["id"]
    creer_compte("admin@edusmart.fr", role=UserRole.ADMIN)
    for en_tetes in (bruno, entetes("admin@edusmart.fr")):
        reponse = client.get(f"/api/predictions/{identifiant}/recommendations", headers=en_tetes)
        assert reponse.status_code == 404
        assert reponse.json() == {"detail": "Prédiction introuvable."}
    assert client.get("/api/predictions/999999/recommendations", headers=alice).status_code == 404
    assert client.get(f"/api/predictions/{identifiant}/recommendations").status_code == 401


def test_ancienne_prediction_sans_recommandations_reste_lisible(client, alice, session_factory) -> None:
    corps = _predire(client, alice)
    with session_factory() as session:  # comme une ligne enregistrée avant la migration 0002
        session.get(Prediction, corps["id"]).recommandations = None
        session.commit()

    lue = client.get(f"/api/predictions/{corps['id']}", headers=alice)
    assert lue.status_code == 200
    assert lue.json()["recommandations"] is None
    assert lue.json()["score"] == corps["score"]
    assert client.get("/api/predictions/me", headers=alice).json()["total"] == 1
    # Même version de modèle : recalculées à partir de la saisie et de l'explication enregistrées.
    recalculees = client.get(f"/api/predictions/{corps['id']}/recommendations", headers=alice)
    assert recalculees.status_code == 200
    assert recalculees.json() == corps["recommandations"]


def test_ancienne_prediction_d_un_autre_modele_409(client, alice, session_factory) -> None:
    corps = _predire(client, alice)
    with session_factory() as session:
        ancienne = session.get(Prediction, corps["id"])
        ancienne.recommandations, ancienne.version_modele = None, "0" * 64
        session.commit()
    reponse = client.get(f"/api/predictions/{corps['id']}/recommendations", headers=alice)
    assert reponse.status_code == 409
    assert "autre version du modèle" in reponse.json()["detail"]
    assert client.get(f"/api/predictions/{corps['id']}", headers=alice).status_code == 200


def test_etudiant_optimal_message_positif(client, alice) -> None:
    optimal = {**EXEMPLE, "heures_etude": 3, "heures_reseaux": 1, "presence": 95, "sommeil": 8, "stress": 3,
               "concentration": 80, "devoirs_a_temps": 100}
    recommandations = _predire(client, alice, optimal)["recommandations"]
    assert recommandations["recommandations"] == []
    assert recommandations["message"].startswith("Bravo")


# --- Simulation ------------------------------------------------------------------------------------


def test_simulation_depuis_une_prediction(client, alice, session_factory) -> None:
    corps = _predire(client, alice)
    reponse = _simuler(client, alice, prediction_id=corps["id"], modifications={"presence": 100, "sommeil": 8})
    assert reponse.status_code == 200
    simulation = reponse.json()
    nouvelle = _predire(client, alice, {**EXEMPLE, "presence": 100, "sommeil": 8})
    assert simulation["score_initial"] == corps["score"]
    assert simulation["score_simule"] == nouvelle["score"]
    assert simulation["ecart"] == round(nouvelle["score"] - corps["score"], 2)
    assert {v["variable"]: v["dans_le_calcul"] for v in simulation["variations"]} == {"presence": True, "sommeil": False}
    assert simulation["mention"] == MENTION_SIMULATION
    with session_factory() as session:  # la simulation n'enregistre rien
        assert session.query(Prediction).count() == 2


def test_simulation_d_une_ancienne_prediction_409(client, alice, session_factory) -> None:
    identifiant = _predire(client, alice)["id"]
    with session_factory() as session:
        session.get(Prediction, identifiant).saisie = {"sleep_hours": 7.0}  # ancien formulaire
        session.commit()
    reponse = _simuler(client, alice, prediction_id=identifiant, modifications={"presence": 90})
    assert reponse.status_code == 409 and "ancien formulaire" in reponse.json()["detail"]


def test_simulation_depuis_une_saisie_et_sans_modification(client, alice) -> None:
    simulation = _simuler(client, alice, base=EXEMPLE, modifications={}).json()
    assert simulation["prediction_id"] is None
    assert simulation["score_simule"] == simulation["score_initial"]
    assert simulation["ecart"] == 0 and simulation["variations"] == []


def test_simulation_signale_les_valeurs_hors_plage_saine(client, alice) -> None:
    simulation = _simuler(client, alice, base=EXEMPLE,
                          modifications={"sommeil": 10, "heures_etude": 9, "heures_reseaux": 6}).json()
    assert len(simulation["avertissements"]) == 3  # étude, sommeil, plus de 24 h


def test_simulation_isolee_par_proprietaire(client, alice, bruno) -> None:
    identifiant = _predire(client, alice)["id"]
    reponse = _simuler(client, bruno, prediction_id=identifiant, modifications={"sommeil": 8})
    assert reponse.status_code == 404


def test_simulation_saisie_invalide_422_par_champ(client, alice) -> None:
    identifiant = _predire(client, alice)["id"]
    reponse = _simuler(client, alice, prediction_id=identifiant,
                       modifications={"sommeil": 30, "presence": "beaucoup", "humeur": 2})
    assert reponse.status_code == 422
    erreurs = {tuple(e["loc"]): e["msg"] for e in reponse.json()["detail"]}
    assert set(erreurs) == {("body", "modifications", "sommeil"), ("body", "modifications", "presence"),
                            ("body", "modifications", "humeur")}
    assert "beaucoup" not in reponse.text

    base = _simuler(client, alice, base={**EXEMPLE, "stress": 0})
    assert base.status_code == 422
    assert [e["loc"] for e in base.json()["detail"]] == [["body", "base", "stress"]]
    incomplete = _simuler(client, alice, base={"sommeil": 7})
    assert incomplete.status_code == 422
    assert len(incomplete.json()["detail"]) == len(EXEMPLE) - 1


@pytest.mark.parametrize("corps", [{}, {"modifications": {"sommeil": 8}},
                                   {"prediction_id": 1, "base": EXEMPLE}, {"base": EXEMPLE, "autre": 1}])
def test_simulation_corps_mal_forme_422(client, alice, corps) -> None:
    reponse = client.post("/api/recommendations/simulation", json=corps, headers=alice)
    assert reponse.status_code == 422


def test_simulation_sans_jeton_401(client) -> None:
    assert client.post("/api/recommendations/simulation", json={"base": EXEMPLE}).status_code == 401


def test_simulation_modele_indisponible_503(client, alice, monkeypatch) -> None:
    monkeypatch.setattr(service, "_modele", None)
    monkeypatch.setattr(service, "_erreur", "Aucun modèle entraîné : le dossier models est vide ou absent.")
    assert _simuler(client, alice, base=EXEMPLE).status_code == 503
