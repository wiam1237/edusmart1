// Palette de commandes (Ctrl + K) : pages et actions selon le rôle, recherche sans accents.

import { MENUS, ROLE_ADMIN } from "./routes.js";

/** Raccourci Ctrl + K (ou Cmd + K sur Mac). */
export function estRaccourciPalette(evenement) {
  return Boolean(evenement.ctrlKey || evenement.metaKey) && !evenement.altKey && evenement.key?.toLowerCase() === "k";
}

/** Minuscules sans accents, pour chercher « resultat » comme « Résultat ». */
export function normaliser(texte) {
  return String(texte ?? "")
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .trim();
}

const ACTIONS = {
  etudiant: [
    { id: "action-predire", libelle: "Faire une nouvelle prédiction", vers: "/predire", motsCles: "score calculer formulaire" },
    { id: "action-dernier", libelle: "Ouvrir mon dernier résultat", action: "dernier-resultat", motsCles: "score detail" },
    { id: "action-question", libelle: "Poser une question à l'assistant", vers: "/assistant", motsCles: "aide conseil" },
  ],
  administrateur: [
    { id: "action-comptes", libelle: "Rechercher un compte", vers: "/admin/comptes", motsCles: "utilisateur email nom" },
    { id: "action-faibles", libelle: "Voir les étudiants à accompagner", vers: "/admin/accompagnement", motsCles: "faible aide" },
    { id: "action-import", libelle: "Importer un fichier de données", vers: "/admin/donnees", motsCles: "csv enquete" },
  ],
};

const COMMUNES = [
  { id: "action-barre", libelle: "Replier ou déplier le menu", action: "basculer-barre", raccourci: "Ctrl B", motsCles: "barre laterale" },
  { id: "action-sortie", libelle: "Se déconnecter", action: "deconnecter", motsCles: "quitter sortir" },
];

/** Commandes de la palette pour un rôle : pages du menu, puis actions. */
export function commandesPour(role) {
  const cle = role === ROLE_ADMIN ? ROLE_ADMIN : "etudiant";
  const pages = (MENUS[role] ?? []).map((lien) => ({
    id: `page-${lien.vers}`,
    groupe: "Pages",
    libelle: lien.libelle,
    vers: lien.vers,
    icone: lien.icone,
    motsCles: "",
  }));
  const actions = [...ACTIONS[cle], ...COMMUNES].map((action) => ({ groupe: "Actions", ...action }));
  return [...pages, ...actions];
}

/** Commande qui reprend le texte tapé (recherche de compte, question à l'assistant). */
export function commandeLibre(role, requete) {
  const texte = String(requete ?? "").trim();
  if (texte.length < 2) {
    return null;
  }
  if (role === ROLE_ADMIN) {
    return {
      id: "libre",
      groupe: "Actions",
      libelle: `Chercher « ${texte} » dans les comptes`,
      vers: `/admin/comptes?recherche=${encodeURIComponent(texte)}`,
    };
  }
  return {
    id: "libre",
    groupe: "Actions",
    libelle: `Demander à l'assistant : « ${texte} »`,
    vers: `/assistant?q=${encodeURIComponent(texte)}`,
  };
}

function rang(commande, requete) {
  const libelle = normaliser(commande.libelle);
  if (libelle.startsWith(requete)) {
    return 0;
  }
  if (libelle.split(/[\s'’-]+/).some((mot) => mot.startsWith(requete))) {
    return 1;
  }
  if (libelle.includes(requete)) {
    return 2;
  }
  if (normaliser(commande.motsCles).split(/\s+/).some((mot) => mot.startsWith(requete))) {
    return 3;
  }
  return -1;
}

/**
 * Commandes qui correspondent à la requête, les meilleures d'abord (ordre d'origine à égalité).
 * Sans requête : toutes les commandes. La commande libre vient en dernier.
 */
export function filtrerCommandes(commandes, requete, role) {
  const cherche = normaliser(requete);
  if (!cherche) {
    return commandes;
  }
  const trouvees = commandes
    .map((commande, index) => ({ commande, index, rang: rang(commande, cherche) }))
    .filter((item) => item.rang >= 0)
    .sort((a, b) => a.rang - b.rang || a.index - b.index)
    .map((item) => item.commande);
  const libre = commandeLibre(role, requete);
  return libre ? [...trouvees, libre] : trouvees;
}

/** Index suivant au clavier, en boucle (flèches haut et bas). */
export function indexSuivant(index, pas, total) {
  if (total <= 0) {
    return -1;
  }
  return (((index + pas) % total) + total) % total;
}
