import { useEffect, useRef } from "react";

import { useValeurAnimee } from "../hooks/useValeurAnimee";
import { DUREE_SCORE_MS } from "../lib/animation";
import { formaterNombre } from "../lib/nombres";

// Demi-cercle de 0 à 100. pathLength=100 : la longueur dessinée est le score lui-même.
const ARC = "M 20 100 A 80 80 0 0 1 180 100";

function point(score) {
  const angle = Math.PI * (1 - Math.max(0, Math.min(100, score)) / 100);
  return { x: 100 + Math.cos(angle) * 80, y: 100 - Math.sin(angle) * 80 };
}

/**
 * Jauge du score sur 100. Le nombre compte jusqu'à `valeur` (900 ms au premier affichage) ;
 * quand `valeur` change, il glisse vers la nouvelle (`duree`). La valeur finale est celle reçue.
 * `reference` : petit repère (le score d'origine, dans la simulation).
 */
export function Jauge({ valeur, reference = null, taille = "grande", duree = DUREE_SCORE_MS, depart = 0, libelle, onFin }) {
  const [courante, fini] = useValeurAnimee(valeur, { duree, depart });
  const surFin = useRef(onFin);
  useEffect(() => {
    surFin.current = onFin;
  });
  useEffect(() => {
    if (fini) {
      surFin.current?.();
    }
  }, [fini]);
  const repere = reference == null ? null : point(reference);
  const texte = libelle ?? `Score estimé : ${formaterNombre(valeur, 1)} sur 100`;
  return (
    <div className={`jauge jauge-${taille}`} role="img" aria-label={texte}>
      <svg viewBox="0 0 200 112" aria-hidden="true">
        <path d={ARC} pathLength="100" className="jauge-fond" />
        <path
          d={ARC}
          pathLength="100"
          className="jauge-plein"
          strokeDasharray="100 100"
          strokeDashoffset={100 - Math.max(0, Math.min(100, courante))}
        />
        {repere && (
          <circle cx={repere.x} cy={repere.y} r="4.5" className="jauge-repere">
            <title>Votre score : {formaterNombre(reference, 1)} sur 100</title>
          </circle>
        )}
      </svg>
      <p className="jauge-texte" aria-hidden="true">
        <span className="jauge-valeur">{formaterNombre(courante, 1)}</span>
        <span className="jauge-sur">sur 100</span>
      </p>
    </div>
  );
}
