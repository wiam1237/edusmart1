import { useMemo, useState } from "react";

import { decouper, trier, triSuivant } from "../lib/tableau";

/** Taille d'un lot chargé depuis l'API (son maximum) : tri et pages se font ensuite dans le navigateur. */
export const TAILLE_LOT = 100;
const TAILLE_PAGE = 20;

/**
 * Tri par colonne et pages de 20 lignes sur une liste déjà chargée.
 * `valeurs` : { cle: (element) => valeur triable }, objet constant défini hors du composant. `initial` : { cle, sens }.
 */
export function useTableau(elements, valeurs, initial) {
  const [tri, setTri] = useState(initial);
  const [numero, setNumero] = useState(1);
  const tries = useMemo(
    () => (tri && valeurs[tri.cle] ? trier(elements ?? [], valeurs[tri.cle], tri.sens) : (elements ?? [])),
    [elements, tri, valeurs],
  );
  const page = decouper(tries, numero, TAILLE_PAGE);
  return {
    page,
    tri,
    trierPar: (cle, sensParDefaut) => {
      setTri((courant) => triSuivant(courant, cle, sensParDefaut));
      setNumero(1);
    },
    allerA: setNumero,
  };
}
