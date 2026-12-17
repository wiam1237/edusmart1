import { useCallback, useEffect, useRef, useState } from "react";

import { ContexteConfirmation } from "../hooks/useConfirmer";

/**
 * Fenêtre de confirmation (élément <dialog> natif : focus gardé dedans, Échap pour annuler).
 * Le bouton « Annuler » reçoit le focus : une action risquée n'est jamais validée par un Entrée distrait.
 */
export function ConfirmationProvider({ children }) {
  const [demande, setDemande] = useState(null);
  const fenetre = useRef(null);
  const annuler = useRef(null);

  const confirmer = useCallback(
    (options) =>
      new Promise((resoudre) => {
        setDemande({ ...options, resoudre, retour: document.activeElement });
      }),
    [],
  );

  useEffect(() => {
    const dialogue = fenetre.current;
    if (demande && dialogue && !dialogue.open) {
      dialogue.showModal();
      annuler.current?.focus();
    }
  }, [demande]);

  function repondre(reponse) {
    const courante = demande;
    fenetre.current?.close();
    setDemande(null);
    courante?.resoudre(reponse);
    if (courante?.retour instanceof HTMLElement && courante.retour.isConnected) {
      courante.retour.focus();
    }
  }

  return (
    <ContexteConfirmation.Provider value={confirmer}>
      {children}
      <dialog
        ref={fenetre}
        className="confirmation"
        aria-labelledby="confirmation-titre"
        aria-describedby="confirmation-message"
        onCancel={(event) => {
          event.preventDefault();
          repondre(false);
        }}
        onClick={(event) => {
          // Un clic sur le fond (hors de la fenêtre) annule.
          if (event.target === fenetre.current) {
            repondre(false);
          }
        }}
      >
        {demande && (
          <div className="confirmation-corps">
            <h2 id="confirmation-titre">{demande.titre}</h2>
            <p id="confirmation-message">{demande.message}</p>
            <div className="actions confirmation-actions">
              <button type="button" className="secondaire" ref={annuler} onClick={() => repondre(false)}>
                Annuler
              </button>
              <button type="button" className={demande.danger ? "danger" : ""} onClick={() => repondre(true)}>
                {demande.bouton ?? "Confirmer"}
              </button>
            </div>
          </div>
        )}
      </dialog>
    </ContexteConfirmation.Provider>
  );
}
