"""L'assistant cite les résultats stockés et le dit quand ils manquent."""

import pytest

from app.models.prediction import Prediction
from app.services.assistant.dialogue import MESSAGE_SANS_PREDICTION, classer_question, repondre
from app.services.assistant.provider import FormateurAncre
from app.services.assistant.reponse import nombre_fr, rediger

SCORE = 17.83
PHRASE_SHAP = "Heures d'étude : 4 h, en dessous de la moyenne ; diminue le score de 5,50 points."


def test_nombre_fr_reprend_la_valeur_stockee() -> None:
    assert nombre_fr(SCORE) == "17,83"
    assert nombre_fr(-5.5) == "-5,50"


def test_classement_des_questions() -> None:
    assert classer_question("Pourquoi ce score ?") == "explication_prediction_individuelle"
    assert classer_question("Que faire pour progresser ?") == "conseils_personnalises"
    assert classer_question("Quels sont les indicateurs de l'enquête ?") == "interpretation_indicateurs"
    assert classer_question("Quelle est l'importance globale SHAP ?") == "exploitation_shap"
    assert classer_question("Bonjour") == "questions_productivite"


def test_le_formateur_refuse_un_contexte_incomplet() -> None:
    try:
        FormateurAncre().complete("pourquoi ?", {"suffisant": False})
    except ValueError:
        return
    raise AssertionError("Le fournisseur a répondu sans contexte suffisant.")


def test_rediger_reprend_la_phrase_shap_stockee() -> None:
    texte = rediger(
        {
            "blocs": ["prediction"],
            "prediction": {
                "id": 4,
                "cree_le": None,
                "score": SCORE,
                "niveau": "Faible",
                "score_borne": False,
                "bornage": None,
                "avertissement_score": "estimation",
                "avertissement_shap": "pas un effet causal",
                "contributions": [{"explication": PHRASE_SHAP, "contribution": -5.5}],
            },
        }
    )
    assert "17,83" in texte
    assert PHRASE_SHAP in texte
    assert "99,99" not in texte


# Les six questions d'exemple du cahier des charges (3.6) et un extrait attendu de la réponse.
QUESTIONS_DU_CAHIER = [
    ("Quel est mon score de productivité estimé ?", "17,83"),
    ("Quels facteurs diminuent ma productivité ?", PHRASE_SHAP),
    ("Est-ce que mon temps de sommeil influence mes résultats ?", "6,5 h par nuit"),
    ("Comment puis-je améliorer ma concentration ?", "60 sur 100"),
    ("Combien d'heures devrais-je consacrer à mes études ?", "4 h par jour"),
    ("Quelles sont les principales causes de ma faible productivité ?", PHRASE_SHAP),
]


@pytest.mark.parametrize(("question", "attendu"), QUESTIONS_DU_CAHIER)
def test_questions_du_cahier_des_charges(client, creer_compte, entetes, session_factory, question, attendu) -> None:
    utilisateur = creer_compte("cahier@exemple.fr")
    with session_factory() as session:
        _prediction(session, utilisateur.id, recommandations=None)
    corps = client.post(
        "/api/assistant/questions", headers=entetes("cahier@exemple.fr"), json={"question": question}).json()
    assert corps["donnees_manquantes"] == []
    assert attendu in corps["reponse"]
    assert not corps["reponse"].startswith("Je réponds uniquement")


def test_habitude_absente_de_l_enquete_jamais_chiffree(client, creer_compte, entetes, session_factory) -> None:
    utilisateur = creer_compte("nuit@exemple.fr")
    with session_factory() as session:
        _prediction(session, utilisateur.id, recommandations=None)
    texte = client.post("/api/assistant/questions", headers=entetes("nuit@exemple.fr"),
                        json={"question": "Le sommeil influence-t-il mon score ?"}).json()["reponse"]
    assert "ne contient pas cette information" in texte and "point(s)" not in texte


def _prediction(session, utilisateur_id: int, *, recommandations: dict | None) -> int:
    prediction = Prediction(
        utilisateur_id=utilisateur_id,
        saisie={"heures_etude": 4, "sommeil": 6.5, "concentration": 60},
        score_brut=SCORE,
        score=SCORE,
        score_borne=False,
        explication={
            "contributions": [
                {
                    "variable": "heures_etude",
                    "libelle": "Heures d'étude par jour",
                    "contribution": -5.5,
                    "sens": "diminue",
                    "explication": PHRASE_SHAP,
                }
            ],
            "avertissement": "Ces contributions décrivent le modèle.",
        },
        recommandations=recommandations,
        version_modele="a" * 64,
    )
    session.add(prediction)
    session.commit()
    return prediction.id


def test_sans_prediction_la_reponse_ne_cite_aucun_score(client, creer_compte, entetes) -> None:
    creer_compte("vide@exemple.fr")
    reponse = client.post(
        "/api/assistant/questions",
        headers=entetes("vide@exemple.fr"),
        json={"question": "Explique mon score"},
    )
    assert reponse.status_code == 200, reponse.text
    corps = reponse.json()
    assert corps["donnees_manquantes"] == ["prediction"]
    assert corps["sources"] == []
    assert corps["reponse"] == MESSAGE_SANS_PREDICTION
    assert "17,83" not in corps["reponse"]


def test_explication_cite_le_score_et_la_phrase_enregistres(client, creer_compte, entetes, session_factory) -> None:
    utilisateur = creer_compte("ada@exemple.fr")
    with session_factory() as session:
        _prediction(session, utilisateur.id, recommandations=None)
    reponse = client.post(
        "/api/assistant/questions",
        headers=entetes("ada@exemple.fr"),
        json={"question": "Pourquoi ai-je ce score ?"},
    )
    assert reponse.status_code == 200, reponse.text
    corps = reponse.json()
    assert corps["capacite"] == "explication_prediction_individuelle"
    assert corps["donnees_manquantes"] == []
    assert "17,83" in corps["reponse"]
    assert PHRASE_SHAP in corps["reponse"]
    assert corps["sources"][0]["type"] == "prediction"


def test_conseil_cite_le_texte_enregistre_et_pas_un_autre(client, creer_compte, entetes, session_factory) -> None:
    utilisateur = creer_compte("bia@exemple.fr")
    with session_factory() as session:
        _prediction(
            session,
            utilisateur.id,
            recommandations={
                "message": "Un seul conseil enregistré.",
                "recommandations": [
                    {
                        "titre": "Ajouter un peu de temps d'étude",
                        "conseil": "Ajoutez une heure, sans dépasser six heures.",
                        "mention": "Estimation statistique, pas une garantie.",
                        "valeur_actuelle": 4,
                        "valeur_cible": 5,
                        "unite": "h",
                        "variable": "heures_etude",
                        "priorite": "haute",
                    }
                ],
                "avertissement": "Pas une garantie.",
            },
        )
    reponse = client.post(
        "/api/assistant/questions",
        headers=entetes("bia@exemple.fr"),
        json={"question": "Quel conseil me donner ?"},
    )
    corps = reponse.json()
    assert corps["capacite"] == "conseils_personnalises"
    assert "Ajouter un peu de temps d'étude" in corps["reponse"]
    assert "priorité haute" in corps["reponse"]
    assert "dormir douze heures" not in corps["reponse"]


def test_sans_recommandations_enregistrees_aucun_conseil_invente(client, creer_compte, entetes, session_factory) -> None:
    utilisateur = creer_compte("cam@exemple.fr")
    with session_factory() as session:
        _prediction(session, utilisateur.id, recommandations=None)
    reponse = client.post(
        "/api/assistant/questions",
        headers=entetes("cam@exemple.fr"),
        json={"question": "Que faire pour améliorer ma productivité ?"},
    )
    corps = reponse.json()
    assert corps["donnees_manquantes"] == ["recommandations"]
    assert "17,83" not in corps["reponse"]


def test_les_indicateurs_ne_reprennent_pas_le_score_personnel(client, creer_compte, entetes, session_factory) -> None:
    utilisateur = creer_compte("dan@exemple.fr")
    with session_factory() as session:
        _prediction(session, utilisateur.id, recommandations=None)
    reponse = client.post(
        "/api/assistant/questions",
        headers=entetes("dan@exemple.fr"),
        json={"question": "Que disent les indicateurs de l'enquête ?"},
    )
    corps = reponse.json()
    assert corps["capacite"] == "interpretation_indicateurs"
    assert "17,83" not in corps["reponse"]
    assert all(source["type"] != "prediction" for source in corps["sources"])


def test_prediction_d_un_autre_compte_introuvable(client, creer_compte, entetes, session_factory) -> None:
    proprietaire = creer_compte("eva@exemple.fr")
    creer_compte("fay@exemple.fr")
    with session_factory() as session:
        identifiant = _prediction(session, proprietaire.id, recommandations=None)
    reponse = client.post(
        "/api/assistant/questions",
        headers=entetes("fay@exemple.fr"),
        json={"question": "Explique cette prédiction", "prediction_id": identifiant},
    )
    assert reponse.status_code == 404


def test_question_vide_refusee_et_route_protegee(client) -> None:
    assert client.post("/api/assistant/questions", json={"question": "Bonjour"}).status_code == 401
    creer = client.post(
        "/api/auth/register",
        json={"email": "guy@exemple.fr", "mot_de_passe": "motdepasse-solide-1", "nom_complet": "Guy"},
    )
    assert creer.status_code == 201
    jeton = client.post("/api/auth/login", data={"username": "guy@exemple.fr", "password": "motdepasse-solide-1"}).json()
    reponse = client.post(
        "/api/assistant/questions",
        headers={"Authorization": f"Bearer {jeton['access_token']}"},
        json={"question": "   "},
    )
    assert reponse.status_code == 422


def test_repondre_sans_prediction_n_appelle_pas_le_fournisseur(db, creer_compte) -> None:
    from app.models.utilisateur import Utilisateur

    cree = creer_compte("hoa@exemple.fr")
    utilisateur = db.get(Utilisateur, cree.id)

    class FournisseurInterdit:
        def complete(self, prompt: str, context: dict) -> str:
            raise AssertionError(prompt)

    resultat = repondre(db, utilisateur, "Explique mon score", fournisseur=FournisseurInterdit())
    assert resultat["donnees_manquantes"] == ["prediction"]
    assert resultat["reponse"] == MESSAGE_SANS_PREDICTION
