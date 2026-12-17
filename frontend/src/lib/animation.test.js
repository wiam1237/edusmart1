import assert from "node:assert/strict";
import test from "node:test";

import { DUREE_SCORE_MS, adoucir, valeurAuTemps } from "./animation.js";

test("le score animé finit exactement sur la valeur de l'API", () => {
  for (const cible of [82.8, 77.32, 0, 100, 63.456789, 89.99]) {
    assert.equal(valeurAuTemps(0, cible, DUREE_SCORE_MS, DUREE_SCORE_MS), cible);
    assert.equal(valeurAuTemps(0, cible, DUREE_SCORE_MS + 500, DUREE_SCORE_MS), cible);
  }
});

test("l'animation part de la valeur de départ et monte sans dépasser la cible", () => {
  assert.equal(valeurAuTemps(40, 82.8, 0, 900), 40);
  let precedente = 40;
  for (let ecoule = 0; ecoule <= 900; ecoule += 15) {
    const valeur = valeurAuTemps(40, 82.8, ecoule, 900);
    assert.ok(valeur >= precedente, `croissante à ${ecoule} ms`);
    assert.ok(valeur <= 82.8, `pas de dépassement à ${ecoule} ms`);
    precedente = valeur;
  }
});

test("une baisse (simulation « Et si… ») finit aussi exactement sur la cible", () => {
  assert.equal(valeurAuTemps(82.8, 79.39, 300, 300), 79.39);
  assert.ok(valeurAuTemps(82.8, 79.39, 150, 300) < 82.8);
  assert.ok(valeurAuTemps(82.8, 79.39, 150, 300) > 79.39);
});

test("sans durée (animations réduites), la valeur finale s'affiche tout de suite", () => {
  assert.equal(valeurAuTemps(0, 82.8, 0, 0), 82.8);
  assert.equal(valeurAuTemps(0, 82.8, 10, -1), 82.8);
});

test("la courbe de ralentissement va de 0 à 1", () => {
  assert.equal(adoucir(0), 0);
  assert.equal(adoucir(1), 1);
  assert.equal(adoucir(2), 1);
  assert.equal(adoucir(-1), 0);
  assert.ok(adoucir(0.5) > 0.5);
});
