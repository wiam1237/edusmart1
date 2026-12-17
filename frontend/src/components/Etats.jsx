import { Lien } from "./Lien";

// Silhouettes de chargement : la forme de la page arrive avant ses données.
const FORMES = {
  page: ["carte haute", "carte", "carte"],
  cartes: ["tuile", "tuile", "tuile", "carte"],
  tableau: ["tableau"],
  resultat: ["duo", "carte", "carte"],
  formulaire: ["formulaire"],
};

/** Chargement en cours : silhouette de la page, annoncée aux lecteurs d'écran. */
export function Chargement({ texte = "Chargement…", forme = "page" }) {
  const blocs = FORMES[forme] ?? FORMES.page;
  return (
    <div className={`silhouette silhouette-${forme}`} role="status" aria-live="polite">
      <span className="sr">{texte}</span>
      {blocs.map((bloc, index) => (
        <div key={index} className={`silhouette-bloc ${bloc}`} aria-hidden="true">
          <span className="silhouette-ligne courte" />
          <span className="silhouette-ligne" />
          <span className="silhouette-ligne moyenne" />
        </div>
      ))}
    </div>
  );
}

/** Erreur claire, avec une action pour réessayer. */
export function Erreur({ erreur, onReessayer, titre = "Impossible d'afficher cette page" }) {
  if (!erreur) {
    return null;
  }
  const message =
    erreur.status === 0
      ? "Le serveur ne répond pas. Vérifiez qu'il est démarré, puis réessayez."
      : erreur.message || "Une erreur est survenue.";
  return (
    <div className="etat etat-erreur" role="alert">
      <strong>{titre}</strong>
      <p>{message}</p>
      {onReessayer && (
        <button type="button" className="secondaire" onClick={onReessayer}>
          Réessayer
        </button>
      )}
    </div>
  );
}

/** Cas vide : une phrase et, si utile, un lien vers l'action suivante. */
export function Vide({ titre, children, action }) {
  return (
    <div className="etat etat-vide">
      {titre && <strong>{titre}</strong>}
      {children && <p>{children}</p>}
      {action && (
        <Lien vers={action.vers} className="bouton">
          {action.libelle}
        </Lien>
      )}
    </div>
  );
}

/**
 * Affiche chargement, erreur ou contenu selon l'état de `useDonnees`.
 * `enfants` reçoit les données une fois chargées.
 */
export function Etat({ etat, titreErreur, forme, children }) {
  if (etat.erreur) {
    return <Erreur erreur={etat.erreur} onReessayer={etat.recharger} titre={titreErreur} />;
  }
  if (etat.chargement && etat.donnees == null) {
    return <Chargement forme={forme} />;
  }
  return children(etat.donnees);
}
