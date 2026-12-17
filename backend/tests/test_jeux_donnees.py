"""Mise à jour des données par l'administrateur : import d'un CSV, validation, trace, recalcul."""

import hashlib
import io

import pytest
from conftest import ROOT, jeu_artificiel, necessite_donnees

from app.core.config import settings
from app.core.roles import UserRole
from app.models.import_donnees import ImportDonnees
from app.services import indicateurs, jeux_donnees

BRUT = ROOT / "data" / "raw"
NOM = "EduSmart_dataset.csv"
ROUTE = "/api/admin/dataset"


def _empreinte(chemin) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


@pytest.fixture
def csv_valide():
    """CSV de n lignes au format attendu."""

    def _csv(n: int = 300) -> list[str]:
        return jeu_artificiel(n).to_csv(index=False).splitlines()

    return _csv


def _octets(lignes: list[str]) -> bytes:
    return ("\n".join(lignes) + "\n").encode("utf-8")


def _modifier(lignes: list[str], ligne_fichier: int, colonne: str, valeur: str) -> None:
    """Remplace une cellule ; ``ligne_fichier`` est le numéro de ligne du fichier (en-tête = 1)."""
    entete = lignes[0].split(",")
    cellules = lignes[ligne_fichier - 1].split(",")
    cellules[entete.index(colonne)] = valeur
    lignes[ligne_fichier - 1] = ",".join(cellules)


@pytest.fixture
def imports(tmp_path, monkeypatch):
    """Dossier d'imports temporaire ; le cache des indicateurs est restauré après le test."""
    dossier = tmp_path / "imports"
    monkeypatch.setattr(settings, "data_imports_dir", str(dossier))
    sauvegarde = (indicateurs._indicateurs, indicateurs._erreur)
    yield dossier
    indicateurs._indicateurs, indicateurs._erreur = sauvegarde


@pytest.fixture
def admin(creer_compte, entetes):
    creer_compte("admin@exemple.fr", role=UserRole.ADMIN)
    return entetes("admin@exemple.fr")


def _envoyer(client, entetes, contenu: bytes, nom: str = NOM):
    return client.post(ROUTE, headers=entetes, files={"fichier": (nom, io.BytesIO(contenu), "text/csv")})


# --- Import valide ---------------------------------------------------------------------------


def test_import_valide_stocke_a_part_sans_toucher_data_raw(client, admin, imports, csv_valide, session_factory) -> None:
    avant = sorted(p.name for p in BRUT.iterdir())
    contenu = _octets(csv_valide(300))
    reponse = _envoyer(client, admin, contenu, nom="mon_jeu.csv")
    assert reponse.status_code == 201, reponse.text
    corps = reponse.json()
    assert corps["statut"] == "valide" and corps["rapport"]["valide"] is True
    assert corps["lignes"] == 300 and corps["rapport"]["erreurs"] == []
    assert corps["nom_fichier"] == "mon_jeu.csv"
    assert corps["administrateur_email"] == "admin@exemple.fr"
    assert corps["sha256"] == hashlib.sha256(contenu).hexdigest()
    assert corps["actif"] is False and "recalcul" in corps["message"]

    dossier = imports / f"{corps['id']:04d}"
    assert (dossier / NOM).read_bytes() == contenu
    assert (dossier / "rapport_validation.json").is_file()
    assert sorted(p.name for p in BRUT.iterdir()) == avant  # data/raw intact

    with session_factory() as session:
        trace = session.get(ImportDonnees, corps["id"])
        assert trace.statut == "valide" and trace.administrateur_email == "admin@exemple.fr"
        assert trace.cree_le is not None and trace.taille_octets == len(contenu)


def test_deux_imports_deux_dossiers_et_doublon_signale(client, admin, imports, csv_valide) -> None:
    contenu = _octets(csv_valide(200))
    premier = _envoyer(client, admin, contenu).json()
    second = _envoyer(client, admin, contenu).json()
    assert premier["dossier"] != second["dossier"]
    assert (imports / f"{premier['id']:04d}").is_dir() and (imports / f"{second['id']:04d}").is_dir()
    codes = [a["code"] for a in second["rapport"]["avertissements"]]
    assert "fichier_identique" in codes


def test_valeurs_manquantes_des_variables_avertissement_seulement(client, admin, imports, csv_valide) -> None:
    lignes = csv_valide(200)
    _modifier(lignes, 4, "presence", "")
    corps = _envoyer(client, admin, _octets(lignes)).json()
    assert corps["statut"] == "valide"
    manquants = {a["colonne"]: a for a in corps["rapport"]["avertissements"] if a["code"] == "valeurs_manquantes"}
    assert manquants["presence"]["lignes_exemples"] == [4]


# --- Fichiers refusés ------------------------------------------------------------------------


def _refuse(client, admin, contenu: bytes) -> dict:
    reponse = _envoyer(client, admin, contenu)
    assert reponse.status_code == 422, reponse.text
    corps = reponse.json()
    assert corps["statut"] == "refuse" and corps["rapport"]["valide"] is False
    assert corps["dossier"] is None and "refusé" in corps["message"]
    return corps


def test_colonnes_manquantes_et_inattendues(client, admin, imports, csv_valide) -> None:
    lignes = [ligne.replace("heures_reseaux", "temps_reseaux", 1) if i == 0 else ligne
              for i, ligne in enumerate(csv_valide(200))]
    corps = _refuse(client, admin, _octets(lignes))
    erreurs = {e["code"]: e for e in corps["rapport"]["erreurs"]}
    assert "heures_reseaux" in erreurs["colonnes_manquantes"]["message"]
    assert "temps_reseaux" in erreurs["colonnes_inattendues"]["message"]
    assert "heures_reseaux" in corps["rapport"]["colonnes_attendues"]
    assert not imports.exists() or not any(imports.iterdir())  # rien de stocké


def test_colonne_repetee(client, admin, imports, csv_valide) -> None:
    lignes = [ligne + ",1" for ligne in csv_valide(200)]
    lignes[0] = lignes[0].rsplit(",", 1)[0] + ",age"
    codes = {e["code"] for e in _refuse(client, admin, _octets(lignes))["rapport"]["erreurs"]}
    assert "colonnes_repetees" in codes


def test_types_et_bornes_avec_numeros_de_ligne(client, admin, imports, csv_valide) -> None:
    lignes = csv_valide(200)
    _modifier(lignes, 3, "age", "vingt-ans")
    _modifier(lignes, 5, "heures_etude", "30")
    _modifier(lignes, 6, "sgpa_precedent", "14")
    _modifier(lignes, 8, "productivity_score", "")
    _modifier(lignes, 10, "presence", "inf")
    corps = _refuse(client, admin, _octets(lignes))
    erreurs = {(e["code"], e["colonne"]): e for e in corps["rapport"]["erreurs"]}
    assert erreurs[("type", "age")]["lignes_exemples"] == [3]
    assert erreurs[("hors_bornes", "heures_etude")]["lignes_exemples"] == [5]
    assert "[0 ; 24]" in erreurs[("hors_bornes", "heures_etude")]["message"]
    assert erreurs[("hors_bornes", "sgpa_precedent")]["lignes_exemples"] == [6]
    assert erreurs[("manquant", "productivity_score")]["lignes_exemples"] == [8]
    assert erreurs[("non_fini", "presence")]["lignes_exemples"] == [10]
    assert "vingt-ans" not in str(corps)  # les valeurs refusées ne sont jamais renvoyées


def test_trop_peu_de_lignes(client, admin, imports, csv_valide) -> None:
    corps = _refuse(client, admin, _octets(csv_valide(20)))
    erreur = next(e for e in corps["rapport"]["erreurs"] if e["code"] == "lignes_insuffisantes")
    assert str(jeux_donnees.LIGNES_MINIMUM) in erreur["message"]


@pytest.mark.parametrize(("contenu", "code"), [(b"", "fichier_vide"), ("é".encode("latin-1") * 50, "encodage")])
def test_fichier_vide_ou_mal_encode(client, admin, imports, contenu, code) -> None:
    assert _refuse(client, admin, contenu)["rapport"]["erreurs"][0]["code"] == code


def test_fichier_trop_volumineux_trace(client, admin, imports, monkeypatch, session_factory) -> None:
    monkeypatch.setattr(settings, "dataset_max_size_mb", 1)
    reponse = _envoyer(client, admin, b"x" * (1024 * 1024 + 10))
    assert reponse.status_code == 413
    with session_factory() as session:
        trace = session.query(ImportDonnees).one()
        assert trace.statut == "refuse" and trace.rapport["erreurs"][0]["code"] == "taille"


def test_refus_trace_en_base(client, admin, imports, csv_valide, session_factory) -> None:
    _refuse(client, admin, _octets(csv_valide(10)))
    with session_factory() as session:
        trace = session.query(ImportDonnees).one()
        assert trace.statut == "refuse" and trace.dossier is None and trace.lignes == 10


def test_dossier_des_imports_jamais_dans_data_raw(client, admin, monkeypatch, csv_valide) -> None:
    monkeypatch.setattr(settings, "data_imports_dir", str(BRUT / "imports"))
    reponse = _envoyer(client, admin, _octets(csv_valide(200)))
    assert reponse.status_code == 503
    assert not (BRUT / "imports").exists()


# --- Droits, historique ----------------------------------------------------------------------


def test_reserve_aux_administrateurs(client, creer_compte, entetes, imports, csv_valide) -> None:
    creer_compte("alice@exemple.fr")
    contenu = _octets(csv_valide(200))
    assert client.post(ROUTE, files={"fichier": (NOM, contenu)}).status_code == 401
    alice = entetes("alice@exemple.fr")
    assert _envoyer(client, alice, contenu).status_code == 403
    assert client.get(ROUTE, headers=alice).status_code == 403
    assert client.post(f"{ROUTE}/1/recalcul", headers=alice).status_code == 403
    assert client.delete(f"{ROUTE}/actif", headers=alice).status_code == 403


def test_historique_qui_quand_resultat(client, admin, imports, csv_valide) -> None:
    valide = _envoyer(client, admin, _octets(csv_valide(200))).json()
    refuse = _envoyer(client, admin, _octets(csv_valide(5))).json()
    page = client.get(ROUTE, headers=admin).json()
    assert page["total"] == 2 and page["import_actif"] is None
    assert [e["id"] for e in page["elements"]] == [refuse["id"], valide["id"]]  # plus récent d'abord
    assert {e["statut"] for e in page["elements"]} == {"valide", "refuse"}
    assert all(e["administrateur_email"] == "admin@exemple.fr" and e["cree_le"] for e in page["elements"])
    detail = client.get(f"{ROUTE}/{refuse['id']}", headers=admin).json()
    assert detail["rapport"]["erreurs"]
    assert client.get(f"{ROUTE}/999999", headers=admin).status_code == 404


def test_trace_conservee_apres_suppression_de_l_administrateur(
    client, creer_compte, entetes, admin, imports, csv_valide, session_factory
) -> None:
    autre = creer_compte("admin2@exemple.fr", role=UserRole.ADMIN)
    corps = _envoyer(client, entetes("admin2@exemple.fr"), _octets(csv_valide(200))).json()
    assert client.delete(f"/api/admin/users/{autre.id}", headers=admin).status_code == 204
    with session_factory() as session:
        trace = session.get(ImportDonnees, corps["id"])
        assert trace.administrateur_id is None and trace.administrateur_email == "admin2@exemple.fr"


# --- Recalcul du pipeline et des indicateurs -------------------------------------------------


def test_recalcul_refuse_pour_un_import_refuse(client, admin, imports, csv_valide) -> None:
    refuse = _envoyer(client, admin, _octets(csv_valide(5))).json()
    assert client.post(f"{ROUTE}/{refuse['id']}/recalcul", headers=admin).status_code == 409
    assert client.post(f"{ROUTE}/999999/recalcul", headers=admin).status_code == 404


@necessite_donnees
def test_recalcul_puis_retour_au_jeu_de_reference(client, admin, imports, csv_valide) -> None:
    processed = ROOT / "data" / "processed"
    empreintes = {nom: _empreinte(processed / nom) for nom in ("jeu_nettoye.csv", "rapport_preparation.json")}
    modele = _empreinte(ROOT / "models" / "preprocesseur.joblib")
    corps = _envoyer(client, admin, _octets(csv_valide(400))).json()

    reponse = client.post(f"{ROUTE}/{corps['id']}/recalcul", headers=admin)
    assert reponse.status_code == 200, reponse.text
    recalcule = reponse.json()
    assert recalcule["actif"] is True and recalcule["recalcule_le"]
    assert recalcule["recalcul"]["statut"] == "reussi"
    assert recalcule["recalcul"]["par"] == "admin@exemple.fr"
    assert sum(recalcule["recalcul"]["dimensions"][c][0] for c in ("X_entrainement", "X_validation")) == 400
    prepare = imports / f"{corps['id']:04d}" / "processed"
    assert (prepare / "jeu_nettoye.csv").is_file() and (prepare / "preprocesseur.joblib").is_file()

    source = client.get("/api/dashboard/indicators", headers=admin).json()
    assert source["source"]["type"] == "jeu_importe" and source["source"]["import_id"] == corps["id"]
    assert source["source"]["lignes"] == 400
    assert source["indicateurs"]["nombre_etudiants_analyses"] is not None
    assert client.get(ROUTE, headers=admin).json()["import_actif"] == corps["id"]
    # Le jeu de référence et le modèle ne sont pas modifiés.
    assert {nom: _empreinte(processed / nom) for nom in empreintes} == empreintes
    assert _empreinte(ROOT / "models" / "preprocesseur.joblib") == modele

    # Redémarrage : le marqueur actif.json est relu.
    indicateurs.initialiser(forcer=True)
    assert indicateurs.indicateurs_reference()["source"]["type"] == "jeu_importe"

    retour = client.delete(f"{ROUTE}/actif", headers=admin)
    assert retour.status_code == 200 and retour.json()["import_actif"] is None
    source = client.get("/api/dashboard/indicators", headers=admin).json()["source"]
    assert source["type"] == "jeu_reference"
    assert not (imports / indicateurs.FICHIER_IMPORT_ACTIF).exists()


def test_recalcul_en_echec_trace(client, admin, imports, csv_valide, session_factory) -> None:
    corps = _envoyer(client, admin, _octets(csv_valide(200))).json()
    (imports / f"{corps['id']:04d}" / NOM).unlink()
    reponse = client.post(f"{ROUTE}/{corps['id']}/recalcul", headers=admin)
    assert reponse.status_code == 409 and NOM in reponse.json()["detail"]
    assert client.get(ROUTE, headers=admin).json()["import_actif"] is None


# --- Réentraînement manuel ---------------------------------------------------------------------


def test_dossier_brut_configurable_pour_le_reentrainement(monkeypatch) -> None:
    from src.data_processing.contract import VARIABLE_DOSSIER_BRUT, raw_directory

    monkeypatch.delenv(VARIABLE_DOSSIER_BRUT, raising=False)
    assert raw_directory() == ROOT / "data" / "raw"
    monkeypatch.setenv(VARIABLE_DOSSIER_BRUT, "data/imports/0001")
    assert raw_directory() == ROOT / "data" / "imports" / "0001"
