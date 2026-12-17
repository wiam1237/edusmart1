import { useState } from "react";

import { formaterNombre } from "../lib/nombres";

const VARIABLES = [
  ["presence", "Présence en cours"],
  ["heures_reseaux", "Réseaux sociaux"],
  ["heures_etude", "Heures d'étude"],
];

/** Score moyen par tranche d'une habitude, au choix. */
export function ScoreParTranche({ tranches }) {
  const [variable, setVariable] = useState(VARIABLES[0][0]);
  const [choisie, setChoisie] = useState(null);
  const lignes = (tranches?.[variable] ?? []).filter((ligne) => ligne.score_moyen != null);
  const detail = lignes.find((ligne) => ligne.tranche === choisie);
  return (
    <div className="tranches">
      <div className="onglets" role="group" aria-label="Habitude à comparer">
        {VARIABLES.map(([nom, libelle]) => (
          <button
            key={nom}
            type="button"
            className={nom === variable ? "" : "secondaire"}
            aria-pressed={nom === variable}
            onClick={() => {
              setVariable(nom);
              setChoisie(null);
            }}
          >
            {libelle}
          </button>
        ))}
      </div>
      <div className="colonnes">
        {lignes.map((ligne) => (
          <button
            key={ligne.tranche}
            type="button"
            className={`colonne${ligne.tranche === choisie ? " choisie" : ""}`}
            aria-label={`${ligne.tranche} : score moyen ${formaterNombre(ligne.score_moyen, 1)}, ${ligne.effectif} étudiants`}
            onMouseEnter={() => setChoisie(ligne.tranche)}
            onFocus={() => setChoisie(ligne.tranche)}
            onClick={() => setChoisie(ligne.tranche)}
          >
            <strong>{formaterNombre(ligne.score_moyen, 1)}</strong>
            <span className="colonne-barre" style={{ height: `${ligne.score_moyen * 1.4}px` }} />
            <small>{ligne.tranche}</small>
          </button>
        ))}
      </div>
      <p className="meta" aria-live="polite">
        {detail
          ? `${detail.tranche} : ${detail.effectif} étudiants, score moyen ${formaterNombre(detail.score_moyen, 1)} sur 100.`
          : "Survolez ou touchez une colonne pour voir le nombre d'étudiants."}
      </p>
    </div>
  );
}
