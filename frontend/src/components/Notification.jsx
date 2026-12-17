import { useCallback, useEffect, useMemo, useState } from "react";

import { ContexteNotification } from "../hooks/useNotifier";

const DUREE_MS = 5000;
const SORTIE_MS = 200;

/** Messages de confirmation (« Prédiction supprimée. »), annoncés aux lecteurs d'écran. */
export function NotificationProvider({ children }) {
  const [message, setMessage] = useState(null);

  const notifier = useCallback((texte, type = "succes") => {
    setMessage({ texte, type, cle: Date.now(), sortie: false });
  }, []);

  const fermer = useCallback(() => {
    setMessage((courant) => (courant ? { ...courant, sortie: true } : courant));
  }, []);

  useEffect(() => {
    if (!message) {
      return undefined;
    }
    if (message.sortie) {
      const fin = setTimeout(() => setMessage(null), SORTIE_MS);
      return () => clearTimeout(fin);
    }
    const minuteur = setTimeout(fermer, DUREE_MS);
    return () => clearTimeout(minuteur);
  }, [message, fermer]);

  const valeur = useMemo(() => ({ notifier }), [notifier]);

  return (
    <ContexteNotification.Provider value={valeur}>
      {children}
      <div className="notification-zone" aria-live="polite" role="status">
        {message && (
          <div key={message.cle} className={`notification ${message.type}${message.sortie ? " sortie" : ""}`}>
            <svg className="notification-icone" viewBox="0 0 24 24" aria-hidden="true">
              {message.type === "erreur" ? <path d="M12 8v5M12 16.5v.01" /> : <path d="M6.5 12.5l3.5 3.5 7.5-8" />}
            </svg>
            <span>{message.texte}</span>
            <button type="button" className="notification-fermer" onClick={fermer} aria-label="Fermer le message">
              ×
            </button>
          </div>
        )}
      </div>
    </ContexteNotification.Provider>
  );
}
