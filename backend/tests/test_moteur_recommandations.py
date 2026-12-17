"""Moteur de recommandations : règles, priorités, plages saines, aucun gain annoncé."""

import json
import random

import pytest

from src.recommendations.engine import (
    MESSAGE_OPTIMAL,
    NOMBRE_MAX_RECOMMANDATIONS,
    ORDRE_PRIORITES,
    SOMMEIL_MAX_SAIN,
    VARIABLES_HEURES,
    recommander,
    valeurs_hors_plage_saine,
)

OPTIMAL = {"heures_etude": 3, "heures_reseaux": 1, "presence": 95, "sommeil": 8, "stress": 3, "concentration": 80,
           "devoirs_a_temps": 100}
EXPLICATION = {"contributions": [{"variable": "heures_etude", "contribution": -0.4},
                                 {"variable": "heures_reseaux", "contribution": 0.2},
                                 {"variable": "presence", "contribution": -3.0}]}


def _conseils(**modifications) -> list[dict]:
    return recommander({**OPTIMAL, **modifications}, EXPLICATION)["recommandations"]


def test_rien_a_ameliorer() -> None:
    resultat = recommander(OPTIMAL, EXPLICATION)
    assert resultat["recommandations"] == [] and resultat["message"] == MESSAGE_OPTIMAL


@pytest.mark.parametrize(("variable", "valeur", "regle", "cible"), [
    ("heures_etude", 1, "ETUDE_REGULIERE", 2), ("heures_reseaux", 6, "RESEAUX_REDUITS", 4),
    ("presence", 70, "PRESENCE_REGULIERE", 80), ("sommeil", 5.5, "SOMMEIL_PLAGE_SAINE", 6.5),
    ("stress", 8, "STRESS_APAISE", 6), ("concentration", 40, "CONCENTRATION_SESSIONS", 50),
    ("devoirs_a_temps", 60, "DEVOIRS_PLANIFIES", 70),
])
def test_chaque_exemple_du_cahier_declenche_sa_regle(variable, valeur, regle, cible) -> None:
    (conseil,) = _conseils(**{variable: valeur})
    assert (conseil["regle"], conseil["valeur_cible"]) == (regle, cible)


def test_origine_et_raison() -> None:
    assert _conseils(presence=70)[0]["raison"].startswith("fait baisser")
    assert _conseils(heures_reseaux=6)[0]["raison"].startswith("pas de baisse")
    sommeil = _conseils(sommeil=5)[0]
    assert sommeil["origine"] == "declare" and sommeil["contribution_shap_actuelle"] is None


def test_aucun_gain_de_points_annonce() -> None:
    resultat = recommander({v: 0 if v not in ("heures_reseaux", "stress") else 10 for v in OPTIMAL}, EXPLICATION)
    assert not [cle for c in resultat["recommandations"] for cle in c if "gain" in cle or "score" in cle]
    assert "gain" not in json.dumps(resultat, ensure_ascii=False).lower()


def test_stress_eleve_oriente_vers_un_accompagnement() -> None:
    assert "service d'accompagnement" in _conseils(stress=8)[0]["conseil"]
    assert "service d'accompagnement" not in _conseils(stress=6)[0]["conseil"]


def test_garde_fous_sur_2000_saisies() -> None:
    alea = random.Random(42)
    for _ in range(2000):
        saisie = {"heures_etude": alea.uniform(0, 12), "heures_reseaux": alea.uniform(0, 12),
                  "presence": alea.uniform(0, 100), "sommeil": alea.uniform(0, 12), "stress": alea.randint(1, 10),
                  "concentration": alea.uniform(0, 100), "devoirs_a_temps": alea.uniform(0, 100)}
        conseils = recommander(saisie, EXPLICATION)["recommandations"]
        assert len(conseils) <= NOMBRE_MAX_RECOMMANDATIONS
        rangs = [ORDRE_PRIORITES.index(c["priorite"]) for c in conseils]
        assert rangs == sorted(rangs)
        cibles = {c["variable"]: c["valeur_cible"] for c in conseils}
        assert cibles.get("sommeil", 0) <= SOMMEIL_MAX_SAIN
        avant = sum(saisie[v] for v in VARIABLES_HEURES)
        assert sum({**saisie, **cibles}[v] for v in VARIABLES_HEURES) <= max(24, avant) + 0.02


def test_valeurs_hors_plage_saine() -> None:
    assert valeurs_hors_plage_saine(OPTIMAL) == []
    assert len(valeurs_hors_plage_saine({**OPTIMAL, "heures_etude": 14, "sommeil": 11})) == 3
