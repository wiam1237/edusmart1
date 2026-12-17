// Calculs d'animation, sans navigateur : testés par animation.test.js.
// Règle : la valeur affichée à la fin est toujours exactement la valeur reçue de l'API.

export const DUREE_SCORE_MS = 900;

/** Courbe de ralentissement : départ rapide, arrivée douce (0 → 0, 1 → 1). */
export function adoucir(t) {
  const borne = Math.min(1, Math.max(0, t));
  return 1 - (1 - borne) ** 3;
}

/**
 * Valeur à afficher `ecoule` ms après le départ d'une animation de `depart` vers `cible`.
 * Renvoie exactement `cible` une fois la durée écoulée (ou si la durée est nulle).
 */
export function valeurAuTemps(depart, cible, ecoule, duree) {
  if (!(duree > 0) || ecoule >= duree) {
    return cible;
  }
  if (ecoule <= 0) {
    return depart;
  }
  return depart + (cible - depart) * adoucir(ecoule / duree);
}

/** L'utilisateur a-t-il demandé de réduire les animations ? */
export function mouvementReduit() {
  return typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches === true;
}
