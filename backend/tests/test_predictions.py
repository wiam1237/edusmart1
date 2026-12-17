"""Route POST /api/predictions et schéma du formulaire, avec le vrai modèle de models/."""

import subprocess
import sys

import pytest
from conftest import ROOT, SAISIE, necessite_modele

from app.core.roles import UserRole
from app.models.prediction import Prediction
from app.services import prediction as service

pytestmark = necessite_modele


@pytest.fixture
def etudiant(creer_compte, entetes):
    creer_compte("etudiant@edusmart.fr")
    return entetes("etudiant@edusmart.fr")


def _erreurs(reponse) -> dict[str, str]:
    assert reponse.status_code == 422, reponse.text
    return {"/".join(map(str, e["loc"][1:])) or "body": e["msg"] for e in reponse.json()["detail"]}


def test_prediction_valide_enregistree(client, etudiant, session_factory) -> None:
    reponse = client.post("/api/predictions", json=SAISIE, headers=etudiant)
    assert reponse.status_code == 201, reponse.text
    corps = reponse.json()
    assert 0 <= corps["score"] <= 100
    assert corps["niveau"]["seuils"] == {"faible_si_inferieur_a": 70.0, "eleve_a_partir_de": 90.0}
    assert corps["saisie"] == {k: float(v) for k, v in SAISIE.items()}
    assert corps["version_modele"] == service.obtenir_modele().version
    with session_factory() as session:
        enregistree = session.get(Prediction, corps["id"])
        assert enregistree.saisie == corps["saisie"] and enregistree.score == corps["score"]
        assert enregistree.explication["contributions"] == corps["explication"]["contributions"]


def test_explication_shap_additive_sur_les_variables_du_modele(client, etudiant) -> None:
    corps = client.post("/api/predictions", json=SAISIE, headers=etudiant).json()
    explication = corps["explication"]
    variables = {v["nom"] for v in service.obtenir_modele().variables}
    assert {c["variable"] for c in explication["contributions"]} == variables
    somme = sum(c["contribution"] for c in explication["contributions"])
    assert explication["valeur_de_base"] + somme == pytest.approx(corps["score_brut"], abs=1e-2)


def test_habitudes_declarees_sans_effet_sur_le_score(client, etudiant) -> None:
    autre = {**SAISIE, "sommeil": 9, "stress": 1, "concentration": 100, "devoirs_a_temps": 100}
    a, b = (client.post("/api/predictions", json=s, headers=etudiant).json() for s in (SAISIE, autre))
    assert a["score"] == b["score"]
    assert a["recommandations"] != b["recommandations"]


def test_sens_de_l_etude_et_des_reseaux(client, etudiant) -> None:
    def score(**m) -> float:
        return client.post("/api/predictions", json={**SAISIE, **m}, headers=etudiant).json()["score"]

    assert score(heures_etude=6) >= score(heures_etude=0)
    assert score(heures_reseaux=0) >= score(heures_reseaux=9)


@pytest.mark.parametrize(("score", "niveau"), [(0, "faible"), (69.99, "faible"), (70, "moyen"), (89.99, "moyen"), (90, "eleve")])
def test_niveaux_aux_seuils_de_indicators(score, niveau) -> None:
    assert service.niveau_du_score(score)["code"] == niveau


def test_saisie_invalide_un_message_par_champ(client, etudiant, session_factory) -> None:
    saisie = {**SAISIE, "heures_etude": -1, "sgpa_precedent": "bien", "sommeil": None, "stress": True,
              "presence": 100.5, "semestre": 2.5, "humeur": 3}
    del saisie["credits"]
    erreurs = _erreurs(client.post("/api/predictions", json=saisie, headers=etudiant))
    assert set(erreurs) == {"heures_etude", "sgpa_precedent", "sommeil", "stress", "presence", "credits", "humeur"}
    assert "hors des bornes [0 ; 24]" in erreurs["heures_etude"]
    assert erreurs["credits"] == "champ manquant" and erreurs["humeur"].startswith("champ inconnu")
    entier = _erreurs(client.post("/api/predictions", json={**SAISIE, "semestre": 2.5}, headers=etudiant))
    assert entier == {"semestre": "nombre entier attendu"}
    with session_factory() as session:
        assert session.query(Prediction).count() == 0


def test_saisie_invalide_ne_renvoie_pas_les_valeurs(client, etudiant) -> None:
    reponse = client.post("/api/predictions", json={**SAISIE, "presence": "secret-123"}, headers=etudiant)
    assert reponse.status_code == 422 and "secret-123" not in reponse.text


@pytest.mark.parametrize("champ", SAISIE)
def test_chaque_champ_manquant_signale(client, etudiant, champ) -> None:
    saisie = {k: v for k, v in SAISIE.items() if k != champ}
    assert _erreurs(client.post("/api/predictions", json=saisie, headers=etudiant)) == {champ: "champ manquant"}


def test_corps_qui_n_est_pas_un_objet(client, etudiant) -> None:
    assert client.post("/api/predictions", json=[1, 2, 3], headers=etudiant).status_code == 422


def test_droits(client, creer_compte, entetes, session_factory) -> None:
    from app.models.utilisateur import Utilisateur

    assert client.post("/api/predictions", json=SAISIE).status_code == 401
    assert client.get("/api/predictions/schema").status_code == 401
    creer_compte("admin@edusmart.fr", role=UserRole.ADMIN)
    assert client.post("/api/predictions", json=SAISIE, headers=entetes("admin@edusmart.fr")).status_code == 201
    compte = creer_compte("inactif@edusmart.fr")
    en_tetes = entetes("inactif@edusmart.fr")
    with session_factory() as session:
        session.get(Utilisateur, compte.id).actif = False
        session.commit()
    assert client.post("/api/predictions", json=SAISIE, headers=en_tetes).status_code == 403


def test_schema_du_formulaire(client, etudiant) -> None:
    corps = client.get("/api/predictions/schema", headers=etudiant).json()
    champs = {c["nom"]: c for c in corps["champs"]}
    assert set(champs) == set(SAISIE)
    assert {n for n, c in champs.items() if c["source"] == "declare"} == {
        "sommeil", "stress", "concentration", "devoirs_a_temps"}
    for champ in champs.values():
        assert champ["libelle"]
        assert champ["minimum"] <= champ["valeur_par_defaut"] <= champ["maximum"]
    # Le niveau d'anglais reste dans l'enquête mais n'est plus demandé (VARIABLES_EXCLUES).
    assert "anglais" not in champs
    assert "divisez-la par 5" in champs["sgpa_precedent"]["aide"]
    assert 0 < corps["erreur_moyenne"] < 10
    # Les valeurs proposées forment une saisie acceptée.
    defaut = {n: c["valeur_par_defaut"] for n, c in champs.items()}
    assert client.post("/api/predictions", json=defaut, headers=etudiant).status_code == 201


def test_modele_indisponible_503(client, etudiant, monkeypatch) -> None:
    monkeypatch.setattr(service, "_modele", None)
    monkeypatch.setattr(service, "_erreur", "Aucun modèle entraîné : le dossier models est vide ou absent.")
    for reponse in (client.post("/api/predictions", json=SAISIE, headers=etudiant),
                    client.get("/api/predictions/schema", headers=etudiant)):
        assert reponse.status_code == 503 and "vide ou absent" in reponse.json()["detail"]
    assert client.get("/api/health").json()["modele"] == "down"


def test_api_sans_xgboost_si_un_autre_modele_est_choisi() -> None:
    """L'image Docker n'installe pas xgboost : le modèle retenu doit se charger sans lui."""
    script = (
        "import sys\n"
        "class Bloque:\n"
        "    def find_spec(self, nom, chemin=None, cible=None):\n"
        "        if nom.split('.')[0] == 'xgboost':\n"
        "            raise ImportError(nom + ' interdit')\n"
        "sys.meta_path.insert(0, Bloque())\n"
        "from app.services import prediction\n"
        "prediction.initialiser()\n"
        "assert prediction.etat_modele() == 'up', 'modèle non chargé'\n"
    )
    resultat = subprocess.run([sys.executable, "-c", script], cwd=ROOT / "backend", capture_output=True, text=True, timeout=180)
    assert resultat.returncode == 0, resultat.stderr
