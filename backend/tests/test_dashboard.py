"""Tableau de bord : indicateurs de l'enquête, importance SHAP globale, statistiques personnelles."""

import json
from datetime import datetime, timedelta, timezone

import pytest
from conftest import ROOT, SAISIE, necessite_donnees, necessite_modele

from app.models.prediction import Prediction
from app.services import indicateurs as service
from src.exploratory_analysis import DASHBOARD_INDICATORS

from app.core.roles import UserRole

ROUTES_ADMINISTRATEUR = ("/api/dashboard/indicators", "/api/dashboard/shap-global")


@pytest.fixture
def etudiant(creer_compte, entetes):
    creer_compte("etudiant@edusmart.fr")
    return entetes("etudiant@edusmart.fr")


@pytest.fixture
def admin(creer_compte, entetes):
    creer_compte("admin@edusmart.fr", role=UserRole.ADMIN)
    return entetes("admin@edusmart.fr")


def test_routes_du_tableau_de_bord_sans_jeton_401(client) -> None:
    for chemin in (*ROUTES_ADMINISTRATEUR, "/api/dashboard/me"):
        assert client.get(chemin).status_code == 401


@pytest.mark.parametrize("chemin", ROUTES_ADMINISTRATEUR)
def test_indicateurs_et_shap_global_interdits_a_un_etudiant_403(client, etudiant, chemin) -> None:
    reponse = client.get(chemin, headers=etudiant)
    assert reponse.status_code == 403
    assert reponse.json()["detail"] == "Accès réservé aux administrateurs."


@necessite_modele
@necessite_donnees
@pytest.mark.parametrize("chemin", ROUTES_ADMINISTRATEUR)
def test_indicateurs_et_shap_global_autorises_a_l_administrateur(client, admin, chemin) -> None:
    assert client.get(chemin, headers=admin).status_code == 200


def test_mes_statistiques_restent_ouvertes_a_l_etudiant(client, etudiant) -> None:
    reponse = client.get("/api/dashboard/me", headers=etudiant)
    assert reponse.status_code == 200
    assert reponse.json()["nombre_predictions"] == 0


# --- Indicateurs de l'enquête --------------------------------------------------------------


@necessite_donnees
def test_indicateurs_de_l_enquete(client, admin) -> None:
    corps = client.get("/api/dashboard/indicators", headers=admin).json()
    assert corps["source"]["type"] == "jeu_reference" and corps["source"]["lignes"] > 500
    assert "ne décrivent pas les utilisateurs" in corps["avertissement"]
    indicateurs = corps["indicateurs"]
    assert tuple(indicateurs) == DASHBOARD_INDICATORS
    assert indicateurs["nombre_etudiants_analyses"] == corps["source"]["lignes"]
    assert sum(n["effectif"] for n in indicateurs["repartition_niveaux_productivite"]["niveaux"]) == corps["source"]["lignes"]
    assert set(indicateurs["score_par_tranche"]) == {"heures_etude", "heures_reseaux", "presence"}


@necessite_donnees
def test_habitudes_de_la_plateforme_a_partir_de_cinq_utilisateurs(client, creer_compte, admin, session_factory) -> None:
    def ajouter(i: int, sommeil: float, concentration: float) -> None:
        compte = creer_compte(f"u{i}@exemple.fr")
        with session_factory() as session:
            session.add(Prediction(utilisateur_id=compte.id, saisie={"sommeil": sommeil, "concentration": concentration},
                                   score=80, score_brut=80, explication={}, version_modele="0" * 64))
            session.commit()

    def lire() -> dict:
        return client.get("/api/dashboard/indicators", headers=admin).json()["habitudes_plateforme"]

    for i, (sommeil, concentration) in enumerate([(6, 40), (7, 60), (8, 90), (7, 70)]):
        ajouter(i, sommeil, concentration)
    assert lire()["utilisateurs"] == 4 and lire()["moyenne_heures_sommeil"] is None
    ajouter(5, 7, 85)
    bloc = lire()
    assert bloc["moyenne_heures_sommeil"] == 7.0
    assert [n["effectif"] for n in bloc["repartition_niveaux_concentration"]["niveaux"]] == [1, 2, 2]


def test_data_processed_absent_message_clair(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr("sys.path", list(__import__("sys").path))
    with pytest.raises(service.IndicateursIndisponibles) as erreur:
        service.charger_jeu_prepare(tmp_path)
    assert erreur.value.status_code == 503
    assert "python -m src.data_processing.pipeline" in erreur.value.message


def test_indicateurs_indisponibles_503(client, admin, monkeypatch) -> None:
    monkeypatch.setattr(service, "_indicateurs", None)
    monkeypatch.setattr(service, "_erreur", "Jeu préparé absent. Lancer : python -m src.data_processing.pipeline.")
    reponse = client.get("/api/dashboard/indicators", headers=admin)
    assert reponse.status_code == 503
    assert "src.data_processing.pipeline" in reponse.json()["detail"]


def test_echec_au_demarrage_journalise(tmp_path, monkeypatch, caplog) -> None:
    monkeypatch.setattr(service, "_indicateurs", None)
    monkeypatch.setattr(service, "_erreur", None)
    monkeypatch.setattr(service.logger, "disabled", False)
    monkeypatch.setattr("sys.path", list(__import__("sys").path))
    (tmp_path / "src").mkdir()
    service.initialiser(tmp_path)
    assert "data/processed" in caplog.text.replace("\\", "/") or "jeu_nettoye.csv" in caplog.text
    with pytest.raises(service.IndicateursIndisponibles):
        service.indicateurs_reference()


# --- Importance SHAP globale ---------------------------------------------------------------------


@necessite_modele
def test_shap_global(client, admin) -> None:
    reponse = client.get("/api/dashboard/shap-global", headers=admin)
    assert reponse.status_code == 200
    corps = reponse.json()
    fichier = json.loads((ROOT / "models" / "shap_importance_globale.json").read_text(encoding="utf-8"))

    assert corps["source"]["type"] == "jeu_reference" and corps["source"]["lignes"] == fichier["lignes"]
    assert corps["variables"] == fichier["variables"]
    assert corps["valeur_de_base"] == fichier["valeur_de_base"]
    assert [v["rang"] for v in corps["variables"]] == list(range(1, len(corps["variables"]) + 1))
    importances = [v["importance_moyenne_abs"] for v in corps["variables"]]
    assert importances == sorted(importances, reverse=True)
    assert abs(sum(v["part_pourcent"] for v in corps["variables"]) - 100) < 1e-6
    assert corps["avertissement"]


# --- Statistiques personnelles ----------------------------------------------------------------------


def test_statistiques_personnelles_sans_prediction(client, etudiant) -> None:
    corps = client.get("/api/dashboard/me", headers=etudiant).json()
    assert corps["source"]["type"] == "historique_personnel"
    assert corps["nombre_predictions"] == 0
    assert corps["dernier_score"] is None and corps["dernier_niveau"] is None
    assert corps["variation_depuis_precedente"] is None and corps["score_moyen"] is None
    assert corps["evolution"] == []


@necessite_modele
def test_statistiques_personnelles(client, creer_compte, entetes, session_factory) -> None:
    creer_compte("alice@edusmart.fr")
    creer_compte("bruno@edusmart.fr")
    alice, bruno = entetes("alice@edusmart.fr"), entetes("bruno@edusmart.fr")
    scores = []
    for heures in (2, 8, 5):
        corps = client.post("/api/predictions", json={**SAISIE, "presence": 50 + 5 * heures}, headers=alice).json()
        scores.append((corps["id"], corps["score"]))
    client.post("/api/predictions", json={**SAISIE, "presence": 100}, headers=bruno)
    # Dates distinctes et croissantes, pour un ordre sans ambiguïté.
    base = datetime(2026, 12, 1, tzinfo=timezone.utc)
    with session_factory() as session:
        for rang, (identifiant, _) in enumerate(scores):
            session.get(Prediction, identifiant).cree_le = base + timedelta(days=rang)
        session.commit()

    corps = client.get("/api/dashboard/me", headers=alice).json()
    valeurs = [s for _, s in scores]
    assert corps["nombre_predictions"] == 3  # la prédiction de Bruno n'est pas comptée
    assert [p["id"] for p in corps["evolution"]] == [i for i, _ in scores]
    assert [p["score"] for p in corps["evolution"]] == valeurs
    assert corps["dernier_score"] == valeurs[-1]
    assert corps["dernier_niveau"]["code"] in {"faible", "moyen", "eleve"}
    assert corps["variation_depuis_precedente"] == round(valeurs[-1] - valeurs[-2], 2)
    assert corps["score_moyen"] == round(sum(valeurs) / 3, 2)
    assert (corps["meilleur_score"], corps["score_le_plus_bas"]) == (max(valeurs), min(valeurs))
    assert client.get("/api/dashboard/me", headers=bruno).json()["nombre_predictions"] == 1


@necessite_modele
def test_evolution_limitee_aux_dernieres_predictions(client, etudiant, monkeypatch) -> None:
    monkeypatch.setattr(service, "POINTS_EVOLUTION_MAX", 2)
    ids = [client.post("/api/predictions", json=SAISIE, headers=etudiant).json()["id"] for _ in range(3)]
    corps = client.get("/api/dashboard/me", headers=etudiant).json()
    assert corps["nombre_predictions"] == 3
    assert [p["id"] for p in corps["evolution"]] == ids[1:]
