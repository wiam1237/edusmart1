// Noms lisibles des colonnes de l'enquête (mêmes libellés que src/explainability/shap_explainer.py).
export const LIBELLES_VARIABLES = {
  heures_etude: "Heures d'étude par jour",
  sessions_etude: "Sessions d'étude par jour",
  heures_reseaux: "Réseaux sociaux par jour",
  heures_competences: "Développement de compétences par jour",
  activites: "Activités parascolaires",
  en_ligne: "Préférence pour les cours en ligne",
  presence: "Présence en cours",
  suivi_enseignant: "Suivi avec un enseignant",
  semestre: "Semestre en cours",
  credits: "Crédits validés",
  sgpa_precedent: "Moyenne du semestre précédent",
  age: "Âge",
  ordinateur: "Ordinateur personnel",
};

export function libelleVariable(nom) {
  return LIBELLES_VARIABLES[nom] ?? nom;
}

/** { faible: { nombre, pourcentage }, … } vers le format du composant Repartition. */
export function versRepartition(parNiveau) {
  return {
    niveaux: ["faible", "moyen", "eleve"]
      .filter((niveau) => parNiveau?.[niveau]?.nombre > 0)
      .map((niveau) => ({ niveau, effectif: parNiveau[niveau].nombre, pourcentage: parNiveau[niveau].pourcentage })),
  };
}
