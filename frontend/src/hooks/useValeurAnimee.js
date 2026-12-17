import { useEffect, useRef, useState } from "react";

import { mouvementReduit, valeurAuTemps } from "../lib/animation";

/**
 * Valeur qui glisse vers `cible` en `duree` ms (requestAnimationFrame), depuis `depart` au premier
 * affichage puis depuis la valeur affichée. Renvoie [valeur, fini]. La dernière image vaut exactement
 * `cible`. Animations réduites : `cible` tout de suite.
 */
export function useValeurAnimee(cible, { duree = 900, depart = 0 } = {}) {
  const reduit = mouvementReduit();
  const [etat, setEtat] = useState(() => ({ valeur: reduit ? cible : depart, fini: reduit }));
  const affichee = useRef(etat.valeur);

  useEffect(() => {
    if (cible == null || !Number.isFinite(Number(cible))) {
      return undefined;
    }
    const debut = affichee.current;
    if (mouvementReduit() || debut === cible) {
      affichee.current = cible;
      setEtat({ valeur: cible, fini: true });
      return undefined;
    }
    let image = 0;
    let premier = null;
    const avancer = (maintenant) => {
      premier ??= maintenant;
      const valeur = valeurAuTemps(debut, cible, maintenant - premier, duree);
      affichee.current = valeur;
      const fini = valeur === cible;
      setEtat({ valeur, fini });
      if (!fini) {
        image = requestAnimationFrame(avancer);
      }
    };
    setEtat((courant) => ({ ...courant, fini: false }));
    image = requestAnimationFrame(avancer);
    return () => cancelAnimationFrame(image);
  }, [cible, duree]);

  return [etat.valeur, etat.fini];
}
