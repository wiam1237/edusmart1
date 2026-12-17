import assert from "node:assert/strict";
import test from "node:test";

import { decouper, trier, triSuivant } from "./tableau.js";

const COMPTES = [
  { nom: "Émile", score: 82.8 },
  { nom: "anna", score: null },
  { nom: "Zoé", score: 64.1 },
  { nom: "Bruno", score: 90 },
];

test("tri des textes sans tenir compte des accents ni des majuscules", () => {
  assert.deepEqual(
    trier(COMPTES, (c) => c.nom).map((c) => c.nom),
    ["anna", "Bruno", "Émile", "Zoé"],
  );
});

test("tri des nombres dans les deux sens, valeurs absentes à la fin", () => {
  assert.deepEqual(
    trier(COMPTES, (c) => c.score, "desc").map((c) => c.score),
    [90, 82.8, 64.1, null],
  );
  assert.deepEqual(
    trier(COMPTES, (c) => c.score, "asc").map((c) => c.score),
    [64.1, 82.8, 90, null],
  );
});

test("le tri ne modifie pas la liste d'origine", () => {
  const copie = [...COMPTES];
  trier(COMPTES, (c) => c.score);
  assert.deepEqual(COMPTES, copie);
});

test("cliquer deux fois la même colonne inverse le sens", () => {
  assert.deepEqual(triSuivant(null, "score", "desc"), { cle: "score", sens: "desc" });
  assert.deepEqual(triSuivant({ cle: "score", sens: "desc" }, "score"), { cle: "score", sens: "asc" });
  assert.deepEqual(triSuivant({ cle: "score", sens: "desc" }, "nom"), { cle: "nom", sens: "asc" });
});

test("découpage en pages au format de l'API", () => {
  const liste = Array.from({ length: 45 }, (_, i) => i);
  const page = decouper(liste, 3, 20);
  assert.deepEqual(page.elements, [40, 41, 42, 43, 44]);
  assert.equal(page.pages, 3);
  assert.equal(decouper(liste, 9, 20).page, 3);
  assert.equal(decouper([], 1, 20).pages, 1);
});
