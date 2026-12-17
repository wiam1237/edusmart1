import { useCallback, useEffect, useRef, useState } from "react";

/**
 * Charge des données au montage et quand `cles` change.
 * Renvoie { donnees, erreur, chargement, recharger, setDonnees }.
 * Une réponse arrivée après un changement de `cles` est ignorée.
 */
export function useDonnees(charger, cles = []) {
  const [tour, setTour] = useState(0);
  const demande = `${JSON.stringify(cles)}#${tour}`;
  // `pour` : la demande à laquelle correspondent données et erreur. Différente de `demande` = chargement.
  const [etat, setEtat] = useState({ donnees: null, erreur: null, pour: null });
  const chargerRef = useRef(charger);

  useEffect(() => {
    chargerRef.current = charger;
  });

  useEffect(() => {
    let ignore = false;
    chargerRef
      .current()
      .then((donnees) => {
        if (!ignore) {
          setEtat({ donnees, erreur: null, pour: demande });
        }
      })
      .catch((erreur) => {
        if (!ignore) {
          setEtat({ donnees: null, erreur, pour: demande });
        }
      });
    return () => {
      ignore = true;
    };
  }, [demande]);

  const recharger = useCallback(() => setTour((n) => n + 1), []);
  const setDonnees = useCallback((donnees) => setEtat((courant) => ({ ...courant, donnees })), []);
  const chargement = etat.pour !== demande;
  return {
    donnees: etat.donnees,
    erreur: chargement ? null : etat.erreur,
    chargement,
    recharger,
    setDonnees,
  };
}
