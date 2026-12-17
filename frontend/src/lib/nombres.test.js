import assert from "node:assert/strict";
import test from "node:test";

import { formaterNombre, formaterScore, formaterValeur, signe } from "./nombres.js";

test("formate un score avec une virgule", () => {
  assert.equal(formaterNombre(60.93), "60,93");
  assert.equal(formaterNombre(null), "—");
});

test("préfixe le sens d'un écart", () => {
  assert.equal(signe(2.7), "+2,70");
  assert.equal(signe(-1.5), "−1,50");
});

test("affiche le score sur 100, jamais en pourcentage", () => {
  assert.equal(formaterScore(77.06), "77,1 / 100");
  assert.equal(formaterScore(null), "—");
  assert.ok(!formaterScore(50).includes("%"));
});

test("affiche une valeur saisie sans décimales inutiles", () => {
  assert.equal(formaterValeur(80), "80");
  assert.equal(formaterValeur(6.5), "6,5");
  assert.equal(formaterValeur(2.85), "2,85");
});
