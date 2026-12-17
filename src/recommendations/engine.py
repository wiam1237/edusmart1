"""Moteur de recommandations : règles explicites, sans promesse de gain.

Chaque conseil vient d'une règle de bonne pratique (``REGLES``). Le moteur ne calcule **pas**
de « points gagnés » : dans l'enquête utilisée, les habitudes influencent peu le score, et
un modèle ne prouve pas un effet. Annoncer un gain serait trompeur.

Deux origines de variables :

- ``modele`` : étude, réseaux sociaux, présence. Elles entrent dans le calcul du score, et le
  conseil cite leur contribution SHAP ;
- ``declare`` : sommeil, stress, concentration, devoirs rendus à temps (``CHAMPS_DECLARES``).
  Absentes de l'enquête, elles ne changent pas le score et ne servent qu'aux conseils.

Garde-fous : objectifs dans des plages saines, petits pas, au plus trois conseils, aucun
conseil médical, total étude + sommeil + réseaux sociaux limité à 24 h.

Démonstration : ``python -m src.recommendations.engine``.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from typing import Any, Mapping

# Champs du formulaire qui ne sont pas des variables du modèle (même forme que ses métadonnées).
CHAMPS_DECLARES: tuple[dict[str, Any], ...] = (
    {"nom": "sommeil", "libelle": "Heures de sommeil par nuit", "unite": "h", "entier": False,
     "bornes_valides": {"min": 0.0, "max": 24.0}, "valeur_par_defaut": 7.0},
    {"nom": "stress", "libelle": "Niveau de stress", "unite": "/10", "entier": True,
     "bornes_valides": {"min": 1.0, "max": 10.0}, "valeur_par_defaut": 5.0},
    {"nom": "concentration", "libelle": "Niveau de concentration", "unite": "/100", "entier": True,
     "bornes_valides": {"min": 0.0, "max": 100.0}, "valeur_par_defaut": 60.0},
    {"nom": "devoirs_a_temps", "libelle": "Devoirs rendus à temps", "unite": "%", "entier": True,
     "bornes_valides": {"min": 0.0, "max": 100.0}, "valeur_par_defaut": 80.0},
)
NOMS_DECLARES = tuple(c["nom"] for c in CHAMPS_DECLARES)

SOMMEIL_MIN_SAIN, SOMMEIL_MAX_SAIN = 7.0, 9.0  # fourchette recommandée pour les jeunes adultes
ETUDE_MAX_RAISONNABLE = 6.0
STRESS_ELEVE = 7.0
HEURES_PAR_JOUR = 24.0
VARIABLES_HEURES = ("heures_etude", "sommeil", "heures_reseaux")
NOMBRE_MAX_RECOMMANDATIONS = 3
ORDRE_PRIORITES = ("haute", "moyenne", "basse")

MENTION = "Conseil de bonne pratique, sans garantie d'effet sur votre score."
MENTION_SIMULATION = (
    "Réaction du modèle à d'autres valeurs. Ce n'est pas la preuve qu'un changement d'habitude aurait cet effet."
)
AVERTISSEMENT = (
    "Ces conseils viennent de règles simples. Ils ne remplacent pas l'avis d'un enseignant, d'un service "
    "d'accompagnement ou d'un professionnel de santé."
)
MESSAGE_OPTIMAL = "Bravo : vos habitudes sont déjà dans les plages visées. Continuez ainsi."


@dataclass(frozen=True)
class Regle:
    """Une règle se déclenche au-delà de ``seuil`` ; au-delà de ``seuil_haut``, la priorité est haute."""

    identifiant: str
    variable: str
    libelle: str
    unite: str
    sens: int  # +1 : valeur trop basse, à augmenter ; -1 : valeur trop haute, à diminuer
    seuil: float
    seuil_haut: float
    objectif: float
    pas_max: float
    titre: str

    def declenchee(self, valeur: float) -> bool:
        return valeur < self.seuil if self.sens > 0 else valeur > self.seuil

    def cible(self, valeur: float) -> float:
        if self.sens > 0:
            return min(self.objectif, valeur + self.pas_max)
        return max(self.objectif, valeur - self.pas_max)

    def priorite(self, valeur: float) -> str:
        if valeur < self.seuil_haut if self.sens > 0 else valeur > self.seuil_haut:
            return "haute"
        return "moyenne" if self.ecart_relatif(valeur) >= 0.25 else "basse"

    def ecart_relatif(self, valeur: float) -> float:
        """Distance au seuil, rapportée à la distance entre le seuil et le seuil de priorité haute."""
        return abs(valeur - self.seuil) / abs(self.seuil_haut - self.seuil)


REGLES: tuple[Regle, ...] = (
    Regle("ETUDE_REGULIERE", "heures_etude", "Heures d'étude par jour", "h", +1, 2, 1, 3, 1,
          "Installer un temps d'étude régulier"),
    Regle("PRESENCE_REGULIERE", "presence", "Présence en cours", "%", +1, 90, 75, 90, 10,
          "Assister plus régulièrement aux cours"),
    Regle("RESEAUX_REDUITS", "heures_reseaux", "Réseaux sociaux par jour", "h", -1, 2, 5, 2, 2,
          "Réduire les distractions numériques"),
    Regle("SOMMEIL_PLAGE_SAINE", "sommeil", "Heures de sommeil par nuit", "h", +1, 7, 6, 8, 1,
          "Dormir un peu plus"),
    Regle("STRESS_APAISE", "stress", "Niveau de stress", "/10", -1, 5, 6.9, 4, 2,
          "Faire baisser la pression"),
    Regle("CONCENTRATION_SESSIONS", "concentration", "Niveau de concentration", "/100", +1, 70, 45, 80, 10,
          "Travailler la concentration"),
    Regle("DEVOIRS_PLANIFIES", "devoirs_a_temps", "Devoirs rendus à temps", "%", +1, 90, 70, 95, 10,
          "Planifier les devoirs"),
)


def _fr(valeur: float) -> str:
    texte = f"{valeur:.2f}".rstrip("0").rstrip(".")
    return (texte if texte not in ("", "-0") else "0").replace(".", ",")


def _conseil(regle: Regle, actuelle: float, cible: float) -> str:
    if regle.variable == "heures_etude":
        return (f"Essayez d'atteindre environ {_fr(cible)} h par jour, en blocs de 25 à 50 minutes séparés de courtes "
                "pauses, à heure fixe.")
    if regle.variable == "presence":
        return (f"Visez {_fr(cible)} % de présence. Dans l'enquête, la présence est l'habitude la plus liée aux "
                "résultats.")
    if regle.variable == "heures_reseaux":
        return (f"Essayez de descendre vers {_fr(cible)} h par jour : notifications coupées et téléphone dans une autre "
                "pièce pendant le travail.")
    if regle.variable == "sommeil":
        return (f"Visez {_fr(cible)} h par nuit en vous couchant un peu plus tôt, à heure régulière, sans écran au lit. "
                f"La plage saine est de {_fr(SOMMEIL_MIN_SAIN)} à {_fr(SOMMEIL_MAX_SAIN)} h.")
    if regle.variable == "stress":
        texte = ("Planifiez la semaine, découpez les gros travaux, gardez des pauses et une activité qui vous fait du "
                 "bien.")
        if actuelle >= STRESS_ELEVE:
            texte += (" Votre stress est élevé : en parler au service d'accompagnement de votre école peut vraiment "
                      "aider, vous n'avez pas à gérer cela seul.")
        return texte
    if regle.variable == "concentration":
        return "Travaillez par sessions courtes, un seul objectif à la fois, dans un endroit calme et sans notifications."
    return ("Notez chaque devoir avec sa date limite, découpez-le en petites tâches et fixez-vous une échéance deux "
            "jours avant la vraie.")


def recommander(
    saisie: Mapping[str, float], explication: Mapping[str, Any], nombre_max: int = NOMBRE_MAX_RECOMMANDATIONS
) -> dict[str, Any]:
    """Au plus ``nombre_max`` conseils, les plus prioritaires d'abord (sérialisable en JSON).

    ``saisie`` : tous les champs validés ; ``explication`` : sortie de ``expliquer_un_etudiant``.
    """
    contributions = {c["variable"]: float(c["contribution"]) for c in explication["contributions"]}
    declenchees = [r for r in REGLES if r.variable in saisie and r.declenchee(float(saisie[r.variable]))]
    declenchees.sort(key=lambda r: (
        ORDRE_PRIORITES.index(r.priorite(float(saisie[r.variable]))),
        -r.ecart_relatif(float(saisie[r.variable])), r.identifiant))

    etat = {v: float(saisie[v]) for v in VARIABLES_HEURES if v in saisie}
    conseils: list[dict[str, Any]] = []
    for regle in declenchees:
        if len(conseils) == nombre_max:
            break
        actuelle = float(saisie[regle.variable])
        cible = regle.cible(actuelle)
        if regle.variable in etat:
            if cible > actuelle:  # une journée ne dépasse pas 24 h
                autres = sum(h for v, h in etat.items() if v != regle.variable)
                cible = min(cible, HEURES_PAR_JOUR - autres)
                if cible <= actuelle:
                    continue
            etat[regle.variable] = cible
        contribution = contributions.get(regle.variable)
        conseils.append({
            "regle": regle.identifiant,
            "variable": regle.variable,
            "libelle": regle.libelle,
            "unite": regle.unite,
            "origine": "declare" if contribution is None else "modele",
            "valeur_actuelle": actuelle,
            "valeur_cible": round(cible, 2),
            "ecart": round(cible - actuelle, 2),
            "contribution_shap_actuelle": contribution,
            "raison": (
                "habitude déclarée, hors du calcul du score" if contribution is None
                else "fait baisser votre score dans le modèle" if contribution < 0
                else "pas de baisse du score dans le modèle, mais une marge de progrès"
            ),
            "priorite": regle.priorite(actuelle),
            "titre": regle.titre,
            "conseil": _conseil(regle, actuelle, cible),
            "mention": MENTION,
        })
    nombre = len(conseils)
    return {
        "recommandations": conseils,
        "message": (
            MESSAGE_OPTIMAL if nombre == 0
            else "Un point à travailler en priorité." if nombre == 1
            else f"Vos {nombre} points à travailler, du plus au moins prioritaire."
        ),
        "avertissement": AVERTISSEMENT,
    }


def valeurs_hors_plage_saine(saisie: Mapping[str, float]) -> list[str]:
    """Messages pour des valeurs (saisies ou simulées) hors des plages saines ou au-delà de 24 h."""
    messages = []
    if float(saisie.get("heures_etude", 0)) > ETUDE_MAX_RAISONNABLE:
        messages.append(f"Au-delà de {_fr(ETUDE_MAX_RAISONNABLE)} h d'étude par jour, la fatigue réduit l'efficacité.")
    sommeil = saisie.get("sommeil")
    if sommeil is not None and not SOMMEIL_MIN_SAIN <= float(sommeil) <= SOMMEIL_MAX_SAIN:
        messages.append(
            f"{_fr(float(sommeil))} h de sommeil est hors de la plage saine "
            f"({_fr(SOMMEIL_MIN_SAIN)} à {_fr(SOMMEIL_MAX_SAIN)} h).")
    total = sum(float(saisie[v]) for v in VARIABLES_HEURES if v in saisie)
    if total > HEURES_PAR_JOUR:
        messages.append(f"Étude + sommeil + réseaux sociaux = {_fr(total)} h : plus que les 24 h d'une journée.")
    return messages


ETUDIANT_EXEMPLE = {
    "heures_etude": 1.0, "heures_reseaux": 5.0, "presence": 80.0, "sgpa_precedent": 2.8, "semestre": 5.0,
    "credits": 60.0, "sommeil": 6.0, "stress": 7.0, "concentration": 55.0, "devoirs_a_temps": 85.0,
}


def main(arguments: list[str] | None = None) -> None:
    from src.explainability.shap_explainer import expliquer_un_etudiant

    parser = argparse.ArgumentParser(description="Recommandations pour l'étudiant exemple.")
    parser.add_argument("--json", action="store_true", help="Afficher la réponse complète en JSON.")
    args = parser.parse_args(arguments)
    explication = expliquer_un_etudiant({v: x for v, x in ETUDIANT_EXEMPLE.items() if v not in NOMS_DECLARES})
    resultat = recommander(ETUDIANT_EXEMPLE, explication)
    if args.json:
        print(json.dumps(resultat, ensure_ascii=False, indent=2))
        return
    print(f"Score estimé : {_fr(explication['score_predit'])}. {resultat['message']}")
    for rang, r in enumerate(resultat["recommandations"], start=1):
        print(f"{rang}. [{r['priorite']}] {r['titre']} : {_fr(r['valeur_actuelle'])} -> {_fr(r['valeur_cible'])} {r['unite']}")
        print(f"   {r['conseil']}")


if __name__ == "__main__":
    main()
