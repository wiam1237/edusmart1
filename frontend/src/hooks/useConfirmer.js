import { createContext, useContext } from "react";

export const ContexteConfirmation = createContext(null);

/**
 * Demande une confirmation dans une fenêtre de l'application (pas la boîte du navigateur).
 * `await confirmer({ titre, message, bouton, danger })` renvoie true ou false.
 */
export function useConfirmer() {
  const contexte = useContext(ContexteConfirmation);
  if (!contexte) {
    throw new Error("Confirmation hors contexte.");
  }
  return contexte;
}
