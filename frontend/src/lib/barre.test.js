import assert from "node:assert/strict";
import test from "node:test";

import { CLE_BARRE, ecrireBarre, estRaccourciBarre, lireBarre } from "./barre.js";

function stockageFactice() {
  const valeurs = new Map();
  return {
    getItem: (cle) => (valeurs.has(cle) ? valeurs.get(cle) : null),
    setItem: (cle, valeur) => valeurs.set(cle, String(valeur)),
    valeurs,
  };
}

test("le choix de la barre est mémorisé et relu", () => {
  const stockage = stockageFactice();
  ecrireBarre(stockage, true);
  assert.equal(stockage.valeurs.get(CLE_BARRE), "repliee");
  assert.equal(lireBarre(stockage, 1920), true);
  ecrireBarre(stockage, false);
  assert.equal(lireBarre(stockage, 800), false);
});

test("sans choix mémorisé : ouverte sur grand écran, repliée sur écran moyen", () => {
  const stockage = stockageFactice();
  assert.equal(lireBarre(stockage, 1920), false);
  assert.equal(lireBarre(stockage, 1280), false);
  assert.equal(lireBarre(stockage, 900), true);
});

test("un stockage indisponible ne casse rien", () => {
  const casse = {
    getItem() {
      throw new Error("refusé");
    },
    setItem() {
      throw new Error("refusé");
    },
  };
  assert.equal(lireBarre(casse, 1920), false);
  assert.doesNotThrow(() => ecrireBarre(casse, true));
  assert.equal(lireBarre(null, 1920), false);
});

test("Ctrl + B et Cmd + B basculent la barre, pas B seul", () => {
  assert.equal(estRaccourciBarre({ ctrlKey: true, key: "b" }), true);
  assert.equal(estRaccourciBarre({ metaKey: true, key: "B" }), true);
  assert.equal(estRaccourciBarre({ key: "b" }), false);
  assert.equal(estRaccourciBarre({ ctrlKey: true, altKey: true, key: "b" }), false);
});
