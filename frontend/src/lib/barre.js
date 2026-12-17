// Barre latérale ouverte ou repliée : choix mémorisé dans le navigateur.

export const CLE_BARRE = "edusmart.barre";
/** En dessous de cette largeur, sans choix mémorisé, la barre démarre repliée. */
export const LARGEUR_REPLI_AUTO = 1100;

/** La barre est-elle repliée ? Choix mémorisé d'abord, sinon selon la largeur de l'écran. */
export function lireBarre(stockage, largeur = Infinity) {
  let valeur = null;
  try {
    valeur = stockage?.getItem(CLE_BARRE) ?? null;
  } catch {
    valeur = null;
  }
  if (valeur === "repliee") {
    return true;
  }
  if (valeur === "ouverte") {
    return false;
  }
  return largeur < LARGEUR_REPLI_AUTO;
}

/** Mémorise le choix. Un stockage indisponible (navigation privée) n'empêche rien. */
export function ecrireBarre(stockage, replie) {
  try {
    stockage?.setItem(CLE_BARRE, replie ? "repliee" : "ouverte");
  } catch {
    // Choix non mémorisé, la barre fonctionne quand même.
  }
}

/** Raccourci Ctrl + B (ou Cmd + B sur Mac). */
export function estRaccourciBarre(evenement) {
  return Boolean(evenement.ctrlKey || evenement.metaKey) && !evenement.altKey && evenement.key?.toLowerCase() === "b";
}
