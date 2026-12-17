export function formaterNombre(valeur, decimales = 2) {
  if (valeur === null || valeur === undefined || Number.isNaN(Number(valeur))) {
    return "—";
  }
  return new Intl.NumberFormat("fr-FR", {
    minimumFractionDigits: decimales,
    maximumFractionDigits: decimales,
  }).format(Number(valeur));
}

export function formaterDate(valeur) {
  if (!valeur) {
    return "—";
  }
  const date = new Date(valeur);
  if (Number.isNaN(date.getTime())) {
    return "—";
  }
  return new Intl.DateTimeFormat("fr-FR", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

export function signe(valeur, decimales = 2) {
  const nombre = Number(valeur);
  if (!Number.isFinite(nombre)) {
    return "—";
  }
  const texte = formaterNombre(Math.abs(nombre), decimales);
  if (nombre > 0) {
    return `+${texte}`;
  }
  if (nombre < 0) {
    return `−${texte}`;
  }
  return texte;
}

/** Score affiché sur 100 (« 77,1 / 100 »), jamais en pourcentage. */
export function formaterScore(valeur, decimales = 1) {
  const texte = formaterNombre(valeur, decimales);
  return texte === "—" ? texte : `${texte} / 100`;
}

/** Nombre lisible : entier sans décimale, sinon une ou deux décimales utiles. */
export function formaterValeur(valeur) {
  const nombre = Number(valeur);
  if (!Number.isFinite(nombre)) {
    return "—";
  }
  if (Number.isInteger(nombre)) {
    return formaterNombre(nombre, 0);
  }
  return formaterNombre(nombre, Math.abs(nombre * 10 - Math.round(nombre * 10)) < 1e-9 ? 1 : 2);
}
