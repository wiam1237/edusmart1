import assert from "node:assert/strict";
import test from "node:test";

import { erreurChamp, nombreSaisi, precedenteDans, saisieCompatible, uniteLisible, valeursModifiees } from "./predictions.js";

const CHAMPS = [
  { nom: "heures_etude", libelle: "Heures d'étude par jour", unite: "h", pas: 0.5, minimum: 0, maximum: 24 },
  { nom: "presence", libelle: "Présence en cours", unite: "%", pas: 0.5, minimum: 0, maximum: 100 },
  { nom: "semestre", libelle: "Semestre en cours", unite: "", pas: 1, minimum: 1, maximum: 24 },
];

test("liste les valeurs modifiées depuis la prédiction précédente", () => {
  const avant = { heures_etude: 2, presence: 80, semestre: 5, anglais: 1 };
  const apres = { heures_etude: 3, presence: 80, semestre: 5 };
  assert.deepEqual(valeursModifiees(avant, apres, CHAMPS), [
    { nom: "heures_etude", libelle: "Heures d'étude par jour", unite: "h", avant: 2, apres: 3 },
  ]);
  assert.deepEqual(valeursModifiees(null, apres, CHAMPS), []);
});

test("trouve la prédiction précédente", () => {
  const liste = [{ id: 9 }, { id: 7 }, { id: 4 }];
  assert.deepEqual(precedenteDans(liste, 9), { id: 7 });
  assert.equal(precedenteDans(liste, 4), null);
  assert.equal(precedenteDans(liste, 1), undefined);
});

test("une saisie de l'ancien formulaire n'est pas compatible avec la simulation", () => {
  assert.ok(saisieCompatible({ heures_etude: 2, presence: 80, semestre: 5 }, CHAMPS));
  assert.ok(!saisieCompatible({ heures_etude: 2, presence: 80, semestre: 5, anglais: 1 }, CHAMPS));
  assert.ok(!saisieCompatible({ heures_etude: 2 }, CHAMPS));
});

test("explique en français ce qui ne va pas dans un champ", () => {
  assert.equal(erreurChamp(CHAMPS[1], ""), "Ce champ est obligatoire.");
  assert.equal(erreurChamp(CHAMPS[1], "abc"), "Entrez un nombre.");
  assert.equal(erreurChamp(CHAMPS[1], "150"), "La valeur maximale est 100.");
  assert.equal(erreurChamp(CHAMPS[2], "2,5"), "Entrez un nombre entier.");
  assert.equal(erreurChamp(CHAMPS[0], "2,5"), null);
  assert.equal(nombreSaisi("2,5"), 2.5);
});

test("écrit les unités en clair", () => {
  assert.equal(uniteLisible("/4"), "sur 4");
  assert.equal(uniteLisible("h"), "h");
  assert.equal(uniteLisible(""), "");
});
