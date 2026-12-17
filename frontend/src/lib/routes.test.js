import assert from "node:assert/strict";
import test from "node:test";

import { MENUS, analyserChemin, estActif, redirection, titreDe } from "./routes.js";

const ETUDIANT = "etudiant";
const ADMIN = "administrateur";
const versPour = (chemin, role) => redirection(analyserChemin(chemin), role);

test("reconnaît une prédiction et le jeton de réinitialisation", () => {
  assert.equal(analyserChemin("/predictions/12").page, "prediction");
  assert.equal(analyserChemin("/predictions/12").id, 12);
  const reset = analyserChemin("/reinitialiser-mot-de-passe?jeton=abc");
  assert.equal(reset.page, "reinitialiser");
  assert.equal(reset.params.get("jeton"), "abc");
});

test("reconnaît les pages d'administration et leurs anciennes adresses", () => {
  assert.equal(analyserChemin("/admin").page, "admin-accueil");
  assert.equal(analyserChemin("/admin/modele").page, "admin-modele");
  assert.equal(analyserChemin("/admin/profils-faibles").page, "admin-accompagnement");
  assert.equal(analyserChemin("/admin/statistiques").page, "admin-accueil");
  assert.equal(analyserChemin("/admin/inconnu").page, "introuvable");
  assert.equal(analyserChemin("/tableau-de-bord").page, "progres");
});

test("sans compte, toute page privée renvoie vers la connexion", () => {
  for (const chemin of ["/", "/predire", "/historique", "/progres", "/assistant", "/profil", "/admin", "/admin/modele"]) {
    assert.equal(versPour(chemin, null), "/connexion", chemin);
  }
  for (const chemin of ["/connexion", "/inscription", "/mot-de-passe-oublie", "/reinitialiser-mot-de-passe"]) {
    assert.equal(versPour(chemin, null), null, chemin);
  }
});

test("un étudiant qui tape une adresse de l'administration revient à son accueil", () => {
  for (const chemin of ["/admin", "/admin/comptes", "/admin/enquete", "/admin/modele", "/admin/statistiques", "/admin/xyz"]) {
    assert.equal(versPour(chemin, ETUDIANT), "/", chemin);
  }
  for (const chemin of ["/", "/predire", "/predictions/3", "/historique", "/progres", "/assistant", "/profil"]) {
    assert.equal(versPour(chemin, ETUDIANT), null, chemin);
  }
});

test("un administrateur qui tape une adresse de l'espace étudiant revient à la vue d'ensemble", () => {
  for (const chemin of ["/", "/predire", "/predictions/3", "/historique", "/progres", "/tableau-de-bord", "/assistant"]) {
    assert.equal(versPour(chemin, ADMIN), "/admin", chemin);
  }
  for (const chemin of ["/admin", "/admin/accompagnement", "/admin/comptes", "/admin/modele", "/profil"]) {
    assert.equal(versPour(chemin, ADMIN), null, chemin);
  }
});

test("une personne connectée ne revoit pas la connexion ni l'inscription", () => {
  assert.equal(versPour("/connexion", ETUDIANT), "/");
  assert.equal(versPour("/inscription", ADMIN), "/admin");
});

test("chaque menu ne contient que les pages de son espace", () => {
  const pagesEtudiant = MENUS[ETUDIANT].map((lien) => lien.page);
  const pagesAdmin = MENUS[ADMIN].map((lien) => lien.page);
  assert.deepEqual(pagesEtudiant, ["accueil", "predire", "historique", "progres", "assistant", "profil"]);
  for (const interdite of ["predire", "assistant", "historique", "accueil", "progres"]) {
    assert.ok(!pagesAdmin.includes(interdite), interdite);
  }
  for (const lien of [...MENUS[ETUDIANT], ...MENUS[ADMIN]]) {
    const role = MENUS[ETUDIANT].includes(lien) ? ETUDIANT : ADMIN;
    assert.equal(versPour(lien.vers, role), null, `${lien.vers} doit s'ouvrir pour ${role}`);
    assert.ok(lien.libelle, "chaque lien a un nom visible");
  }
});

test("titre de l'en-tête et lien actif", () => {
  assert.equal(titreDe(analyserChemin("/progres"), ETUDIANT).titre, "Mes progrès");
  assert.equal(titreDe(analyserChemin("/profil"), ADMIN).sousTitre, "Votre compte administrateur");
  assert.equal(titreDe(analyserChemin("/profil"), ETUDIANT).sousTitre, "Votre compte étudiant");
  const nouvelle = MENUS[ETUDIANT].find((lien) => lien.page === "predire");
  assert.ok(estActif(nouvelle, analyserChemin("/predictions/4")));
});
