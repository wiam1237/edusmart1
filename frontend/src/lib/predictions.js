// Fonctions pures autour des prédictions : comparaison avec la précédente et validation du formulaire.

/**
 * Valeurs qui ont changé entre deux saisies, dans l'ordre des champs du formulaire.
 * Les champs absents du formulaire actuel (ancien formulaire) sont ignorés.
 */
export function valeursModifiees(avant, apres, champs) {
  if (!avant || !apres) {
    return [];
  }
  return champs
    .filter((champ) => champ.nom in avant && champ.nom in apres && Number(avant[champ.nom]) !== Number(apres[champ.nom]))
    .map((champ) => ({
      nom: champ.nom,
      libelle: champ.libelle,
      unite: champ.unite,
      avant: Number(avant[champ.nom]),
      apres: Number(apres[champ.nom]),
    }));
}

/** Prédiction enregistrée juste avant `id` dans une liste triée de la plus récente à la plus ancienne. */
export function precedenteDans(elements, id) {
  const index = elements.findIndex((element) => element.id === id);
  return index >= 0 ? (elements[index + 1] ?? null) : undefined;
}

/** La saisie vient-elle du formulaire actuel ? (sinon : pas de simulation possible) */
export function saisieCompatible(saisie, champs) {
  if (!saisie) {
    return false;
  }
  const noms = new Set(champs.map((champ) => champ.nom));
  return champs.every((champ) => champ.nom in saisie) && Object.keys(saisie).every((nom) => noms.has(nom));
}

/** Message d'erreur en français pour un champ, ou null si la valeur est acceptable. */
export function erreurChamp(champ, brut) {
  const texte = String(brut ?? "").trim().replace(",", ".");
  if (texte === "") {
    return "Ce champ est obligatoire.";
  }
  const nombre = Number(texte);
  if (!Number.isFinite(nombre)) {
    return "Entrez un nombre.";
  }
  if (champ.pas === 1 && !Number.isInteger(nombre)) {
    return "Entrez un nombre entier.";
  }
  if (champ.minimum != null && nombre < champ.minimum) {
    return `La valeur minimale est ${String(champ.minimum).replace(".", ",")}.`;
  }
  if (champ.maximum != null && nombre > champ.maximum) {
    return `La valeur maximale est ${String(champ.maximum).replace(".", ",")}.`;
  }
  return null;
}

/** Valeur numérique d'un champ saisi (virgule acceptée). */
export function nombreSaisi(brut) {
  return Number(String(brut ?? "").trim().replace(",", "."));
}

/** Unité affichable : « sur 4 » plutôt que « /4 ». */
export function uniteLisible(unite) {
  if (!unite) {
    return "";
  }
  return unite.startsWith("/") ? `sur ${unite.slice(1)}` : unite;
}
