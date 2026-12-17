"""Suivi de la plateforme : profils à faible productivité (1.3) et statistiques globales (3.1)."""

from datetime import datetime, timedelta, timezone

import pytest

from app.core.roles import UserRole
from app.models.prediction import Prediction

MAINTENANT = datetime.now(timezone.utc)
SAISIE = {"heures_etude": 1.0, "presence": 60.0}


def _contribution(variable: str, valeur: float) -> dict:
    return {"variable": variable, "libelle": variable.replace("_", " "), "unite": "h", "valeur_saisie": 1.0,
            "moyenne_reference": 2.0, "contribution": valeur,
            "sens": "diminue" if valeur < 0 else "augmente", "explication": f"effet {variable}"}


CONTRIBUTIONS = [
    _contribution("heures_etude", -9.5),
    _contribution("presence", -4.0),
    _contribution("semestre", 1.5),
    _contribution("heures_reseaux", -2.25),
    _contribution("credits", -0.5),
    _contribution("anglais", 0.75),
]


@pytest.fixture
def predire(session_factory):
    """Insère une prédiction datée (sans passer par le modèle)."""

    def _predire(utilisateur_id: int, score: float, il_y_a: timedelta = timedelta(0), contributions=None) -> int:
        with session_factory() as session:
            prediction = Prediction(
                utilisateur_id=utilisateur_id, saisie=SAISIE, score_brut=score, score=score, score_borne=False,
                explication={"contributions": contributions if contributions is not None else CONTRIBUTIONS},
                version_modele="0" * 64, cree_le=MAINTENANT - il_y_a,
            )
            session.add(prediction)
            session.commit()
            return prediction.id

    return _predire


@pytest.fixture
def admin(creer_compte, entetes):
    compte = creer_compte("admin@exemple.fr", role=UserRole.ADMIN, nom_complet="Admin")
    return compte, entetes("admin@exemple.fr")


@pytest.fixture
def population(creer_compte, predire):
    """alice : faible (25) après un 75 ; bruno : remonté à 95 après un 20 ; chloe : faible (35) ;
    david (inactif) : faible (10) ; emma : élevé (92), il y a 40 jours ; farid : aucune prédiction."""
    comptes = {nom: creer_compte(f"{nom}@exemple.fr", nom_complet=nom.title())
               for nom in ("alice", "bruno", "chloe", "emma", "farid")}
    comptes["david"] = creer_compte("david@exemple.fr", nom_complet="David", actif=False)
    predire(comptes["alice"].id, 75, timedelta(days=3))
    predire(comptes["alice"].id, 25, timedelta(days=1))
    predire(comptes["bruno"].id, 20, timedelta(days=5))
    predire(comptes["bruno"].id, 95, timedelta(hours=2))
    predire(comptes["chloe"].id, 35, timedelta(days=10))
    predire(comptes["david"].id, 10, timedelta(days=20))
    predire(comptes["emma"].id, 92, timedelta(days=40))
    return comptes


# --- Profils à faible productivité -------------------------------------------------------------


def test_profils_faibles_derniere_prediction_seulement(client, admin, population) -> None:
    corps = client.get("/api/admin/profils-faibles", headers=admin[1]).json()
    assert corps["source"]["type"] == "plateforme" and corps["seuil_faible"] == 70
    assert [e["utilisateur_email"] for e in corps["elements"]] == [
        "david@exemple.fr", "alice@exemple.fr", "chloe@exemple.fr"]  # score croissant ; bruno est remonté
    assert corps["total"] == 3
    alice = corps["elements"][1]
    assert alice["score"] == 25 and alice["niveau"]["code"] == "faible"
    assert alice["nom_complet"] == "Alice" and alice["role"] == "etudiant" and alice["actif"] is True
    assert corps["elements"][0]["actif"] is False  # un compte inactif reste signalé


def test_facteurs_negatifs_les_plus_forts_d_abord(client, admin, population) -> None:
    profil = client.get("/api/admin/profils-faibles", headers=admin[1]).json()["elements"][0]
    facteurs = profil["facteurs_negatifs"]
    assert [f["variable"] for f in facteurs] == ["heures_etude", "presence", "heures_reseaux"]
    assert all(f["contribution"] < 0 for f in facteurs)
    assert facteurs[0]["explication"] == "effet heures_etude"
    un_seul = client.get("/api/admin/profils-faibles?facteurs=1", headers=admin[1]).json()["elements"][0]
    assert [f["variable"] for f in un_seul["facteurs_negatifs"]] == ["heures_etude"]
    tous = client.get("/api/admin/profils-faibles?facteurs=6", headers=admin[1]).json()["elements"][0]
    assert len(tous["facteurs_negatifs"]) == 4  # seulement les contributions négatives


def test_profil_sans_facteur_negatif(client, admin, creer_compte, predire) -> None:
    gael = creer_compte("gael@exemple.fr")
    predire(gael.id, 69.99, contributions=[_contribution("semestre", 2.0)])
    element = client.get("/api/admin/profils-faibles", headers=admin[1]).json()["elements"][0]
    assert element["facteurs_negatifs"] == []


def test_profils_faibles_pagination_et_egalite_de_date(client, admin, creer_compte, predire, population) -> None:
    page = client.get("/api/admin/profils-faibles?taille=2&page=2", headers=admin[1]).json()
    assert page["total"] == 3 and page["pages"] == 2
    assert [e["utilisateur_email"] for e in page["elements"]] == ["chloe@exemple.fr"]
    # Même horodatage : la plus grande id l'emporte.
    hugo = creer_compte("hugo@exemple.fr")
    predire(hugo.id, 15, timedelta(days=2))
    predire(hugo.id, 75, timedelta(days=2))
    emails = [e["utilisateur_email"] for e in client.get("/api/admin/profils-faibles", headers=admin[1]).json()["elements"]]
    assert "hugo@exemple.fr" not in emails


def test_profils_faibles_parametres_et_droits(client, admin, creer_compte, entetes) -> None:
    vide = client.get("/api/admin/profils-faibles", headers=admin[1]).json()
    assert vide["elements"] == [] and vide["total"] == 0 and vide["pages"] == 1
    assert client.get("/api/admin/profils-faibles?facteurs=8", headers=admin[1]).status_code == 422
    assert client.get("/api/admin/profils-faibles?taille=101", headers=admin[1]).status_code == 422
    assert client.get("/api/admin/profils-faibles").status_code == 401
    creer_compte("alice@exemple.fr")
    assert client.get("/api/admin/profils-faibles", headers=entetes("alice@exemple.fr")).status_code == 403


# --- Statistiques globales -------------------------------------------------------------------


def test_statistiques_comptes_et_predictions(client, admin, population) -> None:
    corps = client.get("/api/admin/statistiques", headers=admin[1]).json()
    assert corps["source"]["type"] == "plateforme" and "enquête" in corps["avertissement"]
    assert corps["comptes"] == {
        "total": 7, "actifs": 6, "inactifs": 1,
        "par_role": {"administrateur": {"total": 1, "actifs": 1, "inactifs": 0},
                     "etudiant": {"total": 6, "actifs": 5, "inactifs": 1}},
    }
    predictions = corps["predictions"]
    assert predictions["total"] == 7
    assert predictions["score_moyen"] == round((75 + 25 + 20 + 95 + 35 + 10 + 92) / 7, 2)
    assert (predictions["score_le_plus_bas"], predictions["score_le_plus_haut"]) == (10, 95)
    assert predictions["utilisateurs_avec_prediction"] == 5
    assert predictions["moyenne_par_utilisateur"] == 1.4


def test_statistiques_niveaux_sur_la_derniere_prediction(client, admin, population) -> None:
    niveaux = client.get("/api/admin/statistiques", headers=admin[1]).json()["niveaux_utilisateurs"]
    # Dernières : alice 25, bruno 95, chloe 35, david 10, emma 92.
    assert niveaux["utilisateurs"] == 5 and niveaux["score_moyen"] == 51.4
    assert niveaux["repartition"] == {
        "faible": {"nombre": 3, "pourcentage": 60.0},
        "moyen": {"nombre": 0, "pourcentage": 0.0},
        "eleve": {"nombre": 2, "pourcentage": 40.0},
    }


def test_statistiques_activite_recente(client, admin, population) -> None:
    activite = client.get("/api/admin/statistiques", headers=admin[1]).json()["activite"]
    assert activite["7_jours"] == {"predictions": 4, "utilisateurs_actifs": 2, "nouveaux_comptes": 7}
    assert activite["30_jours"] == {"predictions": 6, "utilisateurs_actifs": 4, "nouveaux_comptes": 7}
    serie = activite["predictions_par_jour"]
    assert len(serie) == 14 and serie[-1]["jour"] == MAINTENANT.date().isoformat()
    assert sum(point["predictions"] for point in serie) == 5  # 40 j et 20 j : hors des 14 jours
    assert activite["derniere_prediction_le"].endswith("Z")
    assert activite["derniere_inscription_le"] is not None


def test_statistiques_base_vide(client, admin) -> None:
    corps = client.get("/api/admin/statistiques", headers=admin[1]).json()
    assert corps["comptes"]["total"] == 1
    assert corps["predictions"]["total"] == 0 and corps["predictions"]["score_moyen"] is None
    assert corps["niveaux_utilisateurs"]["repartition"]["faible"] == {"nombre": 0, "pourcentage": None}
    assert corps["activite"]["derniere_prediction_le"] is None


def test_statistiques_separees_de_l_enquete(client, admin, population) -> None:
    texte = client.get("/api/admin/statistiques", headers=admin[1]).text
    assert "jeu_reference" not in texte


def test_statistiques_reservees_aux_administrateurs(client, creer_compte, entetes) -> None:
    assert client.get("/api/admin/statistiques").status_code == 401
    creer_compte("alice@exemple.fr")
    assert client.get("/api/admin/statistiques", headers=entetes("alice@exemple.fr")).status_code == 403
