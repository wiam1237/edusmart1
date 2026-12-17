import { useEffect, useId, useMemo, useRef, useState } from "react";

import { commandesPour, filtrerCommandes, indexSuivant } from "../lib/palette";
import { Icone } from "./Icone";

/**
 * Palette de commandes (Ctrl + K) : chercher une page ou lancer une action, au clavier.
 * Flèches pour choisir, Entrée pour lancer, Échap pour fermer. `executer(commande)` fait le travail.
 */
export function Palette({ role, onFermer, executer }) {
  const [requete, setRequete] = useState("");
  const [choix, setChoix] = useState(0);
  const champ = useRef(null);
  const liste = useRef(null);
  const fenetre = useRef(null);
  const id = useId();
  const commandes = useMemo(() => commandesPour(role), [role]);
  const resultats = useMemo(() => filtrerCommandes(commandes, requete, role), [commandes, requete, role]);
  const actif = resultats.length ? Math.min(choix, resultats.length - 1) : -1;

  useEffect(() => {
    const dialogue = fenetre.current;
    const retour = document.activeElement;
    dialogue?.showModal();
    champ.current?.focus();
    return () => {
      dialogue?.close();
      if (retour instanceof HTMLElement && retour.isConnected) {
        retour.focus();
      }
    };
  }, []);

  useEffect(() => {
    liste.current?.querySelector('[aria-selected="true"]')?.scrollIntoView({ block: "nearest" });
  }, [actif]);

  function lancer(commande) {
    if (commande) {
      onFermer();
      executer(commande);
    }
  }

  function touche(event) {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      setChoix(indexSuivant(actif, event.key === "ArrowDown" ? 1 : -1, resultats.length));
    } else if (event.key === "Home" && resultats.length) {
      event.preventDefault();
      setChoix(0);
    } else if (event.key === "End" && resultats.length) {
      event.preventDefault();
      setChoix(resultats.length - 1);
    } else if (event.key === "Enter") {
      event.preventDefault();
      lancer(resultats[actif]);
    }
  }

  return (
    <dialog
      ref={fenetre}
      className="palette"
      aria-label="Aller à une page ou lancer une action"
      onCancel={(event) => {
        event.preventDefault();
        onFermer();
      }}
      onClick={(event) => {
        if (event.target === fenetre.current) {
          onFermer();
        }
      }}
    >
      <div className="palette-corps">
        <div className="palette-saisie">
          <svg className="icone-svg" viewBox="0 0 24 24" aria-hidden="true">
            <circle cx="11" cy="11" r="6" />
            <path d="M20 20l-4.5-4.5" />
          </svg>
          <input
            ref={champ}
            type="text"
            role="combobox"
            aria-expanded="true"
            aria-controls={`${id}-liste`}
            aria-activedescendant={actif >= 0 ? `${id}-${actif}` : undefined}
            aria-autocomplete="list"
            aria-label="Rechercher une page ou une action"
            placeholder={role === "administrateur" ? "Page, action ou nom d'un compte…" : "Page, action ou question…"}
            value={requete}
            onChange={(event) => {
              setRequete(event.target.value);
              setChoix(0);
            }}
            onKeyDown={touche}
          />
          <kbd>Échap</kbd>
        </div>
        <ul ref={liste} id={`${id}-liste`} role="listbox" className="palette-liste" aria-label="Résultats">
          {resultats.length === 0 && <li className="palette-vide">Aucun résultat. Essayez un autre mot.</li>}
          {resultats.map((commande, index) => {
            const titre = index === 0 || resultats[index - 1].groupe !== commande.groupe ? commande.groupe : null;
            return (
              <li key={commande.id} role="presentation">
                {titre && (
                  <span className="palette-groupe" aria-hidden="true">
                    {titre}
                  </span>
                )}
                <div
                  id={`${id}-${index}`}
                  role="option"
                  aria-selected={index === actif}
                  className="palette-option"
                  onPointerMove={() => index !== actif && setChoix(index)}
                  onClick={() => lancer(commande)}
                >
                  <Icone nom={commande.icone ?? (commande.vers ? "fleche" : "eclair")} />
                  <span>{commande.libelle}</span>
                  {commande.raccourci && <kbd>{commande.raccourci}</kbd>}
                </div>
              </li>
            );
          })}
        </ul>
        <p className="palette-aide" aria-hidden="true">
          <kbd>↑</kbd> <kbd>↓</kbd> choisir <kbd>Entrée</kbd> ouvrir <kbd>Ctrl K</kbd> fermer
        </p>
      </div>
    </dialog>
  );
}
