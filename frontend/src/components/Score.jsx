import { useDonnees } from "../hooks/useDonnees";
import { formaterNombre, signe } from "../lib/nombres";
import * as api from "../services/api";
import { Niveau } from "./Avertissement";

/** Score sur 100 en grand, avec son niveau. */
export function Score({ valeur, niveau, taille = "grand" }) {
  return (
    <p className={`score score-${taille}`}>
      <span className="score-valeur">{formaterNombre(valeur, 1)}</span>
      <span className="score-sur"> / 100</span>
      <Niveau niveau={niveau} />
    </p>
  );
}

/** Écart de score en points, coloré selon le sens. */
export function Ecart({ valeur }) {
  if (valeur == null) {
    return null;
  }
  const classe = valeur > 0 ? "hausse" : valeur < 0 ? "baisse" : "";
  return <span className={`delta ${classe}`}>{signe(valeur, 1)} pt{Math.abs(valeur) >= 2 ? "s" : ""}</span>;
}

/** Phrase courte : le score est une estimation, avec l'erreur moyenne du modèle. */
export function NoteEstimation() {
  const { donnees } = useDonnees(api.schemaPrediction);
  return (
    <p className="note-estimation">
      Ce score est une estimation, pas une note
      {donnees?.erreur_moyenne != null
        ? ` : le modèle se trompe en moyenne de ${formaterNombre(donnees.erreur_moyenne, 1)} points.`
        : "."}
    </p>
  );
}
