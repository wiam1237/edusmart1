import assert from "node:assert/strict";
import test from "node:test";

import { commandesPour, estRaccourciPalette, filtrerCommandes, indexSuivant, normaliser } from "./palette.js";

const ETUDIANT = "etudiant";
const ADMIN = "administrateur";
const libelles = (liste) => liste.map((commande) => commande.libelle);

test("Ctrl + K et Cmd + K ouvrent la palette", () => {
  assert.equal(estRaccourciPalette({ ctrlKey: true, key: "k" }), true);
  assert.equal(estRaccourciPalette({ metaKey: true, key: "K" }), true);
  assert.equal(estRaccourciPalette({ key: "k" }), false);
});

test("l'étudiant ne voit que ses pages et ses actions", () => {
  const commandes = commandesPour(ETUDIANT);
  const adresses = commandes.map((commande) => commande.vers).filter(Boolean);
  assert.ok(adresses.includes("/predire"));
  assert.ok(adresses.includes("/progres"));
  assert.ok(adresses.every((vers) => !vers.startsWith("/admin")), "aucune page d'administration");
  assert.ok(libelles(commandes).includes("Ouvrir mon dernier résultat"));
});

test("l'administrateur ne voit que les pages de l'administration (et son profil)", () => {
  const adresses = commandesPour(ADMIN)
    .map((commande) => commande.vers)
    .filter(Boolean);
  assert.ok(adresses.includes("/admin/modele"));
  assert.ok(adresses.every((vers) => vers.startsWith("/admin") || vers === "/profil"));
});

test("la recherche ignore accents et majuscules, et classe les débuts de mot d'abord", () => {
  assert.equal(normaliser("  Étudiants À accompagner "), "etudiants a accompagner");
  const trouvees = filtrerCommandes(commandesPour(ETUDIANT), "progres", ETUDIANT);
  assert.equal(trouvees[0].libelle, "Mes progrès");
  const modele = filtrerCommandes(commandesPour(ADMIN), "MODELE", ADMIN);
  assert.equal(modele[0].vers, "/admin/modele");
});

test("le texte tapé devient une action utile selon le rôle", () => {
  const etudiant = filtrerCommandes(commandesPour(ETUDIANT), "dormir plus", ETUDIANT).at(-1);
  assert.equal(etudiant.vers, "/assistant?q=dormir%20plus");
  const admin = filtrerCommandes(commandesPour(ADMIN), "lina", ADMIN).at(-1);
  assert.equal(admin.vers, "/admin/comptes?recherche=lina");
  assert.equal(filtrerCommandes(commandesPour(ETUDIANT), "", ETUDIANT).length, commandesPour(ETUDIANT).length);
});

test("les flèches bouclent dans la liste", () => {
  assert.equal(indexSuivant(0, 1, 3), 1);
  assert.equal(indexSuivant(2, 1, 3), 0);
  assert.equal(indexSuivant(0, -1, 3), 2);
  assert.equal(indexSuivant(0, 1, 0), -1);
});
