// Routes de l'application, espace de chaque page, menus et règles de redirection selon le rôle.
// Fonctions pures : testées par routes.test.js sans navigateur.

export const ROLE_ETUDIANT = "etudiant";
export const ROLE_ADMIN = "administrateur";

// Espace d'une page : public (sans compte), etudiant, admin, ou commun (les deux rôles).
const PAGES = {
  "/": { page: "accueil", espace: "etudiant" },
  "/connexion": { page: "connexion", espace: "public" },
  "/inscription": { page: "inscription", espace: "public" },
  "/mot-de-passe-oublie": { page: "oublie", espace: "public" },
  "/reinitialiser-mot-de-passe": { page: "reinitialiser", espace: "public" },
  "/predire": { page: "predire", espace: "etudiant" },
  "/historique": { page: "historique", espace: "etudiant" },
  "/progres": { page: "progres", espace: "etudiant" },
  // Ancienne adresse du tableau de bord étudiant.
  "/tableau-de-bord": { page: "progres", espace: "etudiant" },
  "/assistant": { page: "assistant", espace: "etudiant" },
  "/profil": { page: "profil", espace: "commun" },
  "/admin": { page: "admin-accueil", espace: "admin" },
  "/admin/accompagnement": { page: "admin-accompagnement", espace: "admin" },
  "/admin/comptes": { page: "admin-comptes", espace: "admin" },
  "/admin/predictions": { page: "admin-predictions", espace: "admin" },
  "/admin/donnees": { page: "admin-donnees", espace: "admin" },
  "/admin/enquete": { page: "admin-enquete", espace: "admin" },
  "/admin/modele": { page: "admin-modele", espace: "admin" },
  // Anciennes adresses de l'administration.
  "/admin/statistiques": { page: "admin-accueil", espace: "admin" },
  "/admin/profils-faibles": { page: "admin-accompagnement", espace: "admin" },
};

export const ACCUEIL = { [ROLE_ETUDIANT]: "/", [ROLE_ADMIN]: "/admin" };

export const MENUS = {
  [ROLE_ETUDIANT]: [
    { vers: "/", page: "accueil", libelle: "Accueil", icone: "grille" },
    { vers: "/predire", page: "predire", libelle: "Nouvelle prédiction", icone: "cible", aussi: ["prediction"] },
    { vers: "/historique", page: "historique", libelle: "Historique", icone: "liste" },
    { vers: "/progres", page: "progres", libelle: "Mes progrès", icone: "courbe" },
    { vers: "/assistant", page: "assistant", libelle: "Assistant", icone: "bulle" },
    { vers: "/profil", page: "profil", libelle: "Profil", icone: "personne" },
  ],
  [ROLE_ADMIN]: [
    { vers: "/admin", page: "admin-accueil", libelle: "Vue d'ensemble", icone: "grille" },
    { vers: "/admin/accompagnement", page: "admin-accompagnement", libelle: "Étudiants à accompagner", icone: "drapeau" },
    { vers: "/admin/comptes", page: "admin-comptes", libelle: "Comptes", icone: "groupe" },
    { vers: "/admin/predictions", page: "admin-predictions", libelle: "Prédictions", icone: "liste" },
    { vers: "/admin/donnees", page: "admin-donnees", libelle: "Données", icone: "dossier" },
    { vers: "/admin/enquete", page: "admin-enquete", libelle: "Enquête", icone: "barres" },
    { vers: "/admin/modele", page: "admin-modele", libelle: "Modèle", icone: "puce" },
    { vers: "/profil", page: "profil", libelle: "Profil", icone: "personne" },
  ],
};

const TITRES = {
  accueil: ["Accueil", "Votre dernier score et ce qui compte maintenant"],
  predire: ["Nouvelle prédiction", "Vos habitudes et votre parcours, en quelques chiffres"],
  prediction: ["Résultat", "Votre score estimé, expliqué"],
  historique: ["Historique", "Toutes vos prédictions, de la plus récente à la plus ancienne"],
  progres: ["Mes progrès", "Vos scores dans le temps"],
  assistant: ["Assistant", "Des réponses tirées de vos résultats"],
  "admin-accueil": ["Vue d'ensemble", "Activité de la plateforme"],
  "admin-accompagnement": ["Étudiants à accompagner", "Comptes dont la dernière estimation est faible"],
  "admin-comptes": ["Comptes", "Rechercher, activer, désactiver et gérer les rôles"],
  "admin-predictions": ["Prédictions", "Toutes les prédictions enregistrées"],
  "admin-donnees": ["Données", "Imports de fichiers et rapports de validation"],
  "admin-enquete": ["Enquête", "Ce que disent les données qui ont servi à entraîner le modèle"],
  "admin-modele": ["Modèle", "Comparaison des modèles, choix et limites"],
  introuvable: ["Page introuvable", ""],
};

const SOUS_TITRE_PROFIL = {
  [ROLE_ETUDIANT]: "Votre compte étudiant",
  [ROLE_ADMIN]: "Votre compte administrateur",
};

export function analyserChemin(href) {
  const url = new URL(href, "http://edusmart.local");
  const chemin = url.pathname.replace(/\/+$/, "") || "/";
  const prediction = chemin.match(/^\/predictions\/(\d+)$/);
  if (prediction) {
    return { page: "prediction", espace: "etudiant", id: Number(prediction[1]), chemin, params: url.searchParams };
  }
  const connue = PAGES[chemin];
  const espaceInconnu = chemin.startsWith("/admin/") ? "admin" : "commun";
  return {
    page: connue?.page ?? "introuvable",
    espace: connue?.espace ?? espaceInconnu,
    id: null,
    chemin,
    params: url.searchParams,
  };
}

/** Pages accessibles sans compte. */
export const PAGES_PUBLIQUES = new Set(["connexion", "inscription", "oublie", "reinitialiser"]);

/**
 * Adresse vers laquelle renvoyer, ou null si la page peut s'afficher.
 * - sans compte : toute page non publique renvoie vers la connexion ;
 * - avec un compte : les pages publiques (connexion, inscription) renvoient à l'accueil du rôle ;
 * - une page de l'autre espace renvoie à l'accueil du bon rôle.
 */
export function redirection(route, role) {
  if (!role) {
    return PAGES_PUBLIQUES.has(route.page) ? null : "/connexion";
  }
  const accueil = ACCUEIL[role] ?? "/";
  if (route.page === "connexion" || route.page === "inscription") {
    return accueil;
  }
  if (route.espace === "commun" || route.espace === "public") {
    return null;
  }
  const espaceDuRole = role === ROLE_ADMIN ? "admin" : "etudiant";
  return route.espace === espaceDuRole ? null : accueil;
}

/** Titre et sous-titre de l'en-tête, adaptés au rôle. */
export function titreDe(route, role) {
  if (route.page === "profil") {
    return { titre: "Profil", sousTitre: SOUS_TITRE_PROFIL[role] ?? "" };
  }
  const [titre, sousTitre] = TITRES[route.page] ?? TITRES.introuvable;
  return { titre, sousTitre };
}

/** Lien du menu actif pour la route courante. */
export function estActif(lien, route) {
  return lien.page === route.page || (lien.aussi ?? []).includes(route.page);
}
