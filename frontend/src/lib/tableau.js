// Tri et découpage des tableaux de l'administration, sans navigateur.

const COMPARER_TEXTE = new Intl.Collator("fr", { sensitivity: "base", numeric: true });

/** Copie triée de `elements` selon `valeur(element)` ; les valeurs absentes vont toujours à la fin. */
export function trier(elements, valeur, sens = "asc") {
  const facteur = sens === "desc" ? -1 : 1;
  return [...elements].sort((a, b) => {
    const va = valeur(a);
    const vb = valeur(b);
    const absenteA = va === null || va === undefined || va === "";
    const absenteB = vb === null || vb === undefined || vb === "";
    if (absenteA || absenteB) {
      return absenteA === absenteB ? 0 : absenteA ? 1 : -1;
    }
    if (typeof va === "number" && typeof vb === "number") {
      return (va - vb) * facteur;
    }
    return COMPARER_TEXTE.compare(String(va), String(vb)) * facteur;
  });
}

/** Sens suivant quand on clique une colonne : même colonne → inverse, sinon le sens par défaut. */
export function triSuivant(courant, cle, sensParDefaut = "asc") {
  if (courant?.cle === cle) {
    return { cle, sens: courant.sens === "asc" ? "desc" : "asc" };
  }
  return { cle, sens: sensParDefaut };
}

/** Page `numero` (à partir de 1) d'une liste déjà chargée, au format des pages de l'API. */
export function decouper(elements, numero, taille) {
  const pages = Math.max(1, Math.ceil(elements.length / taille));
  const page = Math.min(Math.max(1, numero), pages);
  return {
    elements: elements.slice((page - 1) * taille, page * taille),
    total: elements.length,
    page,
    pages,
  };
}
