import { createContext, useContext } from "react";

export const ContexteNotification = createContext(null);

/** Affiche un message de confirmation : notifier("Prédiction supprimée."). */
export function useNotifier() {
  const contexte = useContext(ContexteNotification);
  if (!contexte) {
    throw new Error("Notification hors contexte.");
  }
  return contexte.notifier;
}
