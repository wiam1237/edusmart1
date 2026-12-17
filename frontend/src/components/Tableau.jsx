const SENS = { asc: "ascending", desc: "descending" };

/**
 * En-tête de colonne triable : un bouton, et aria-sort pour les lecteurs d'écran.
 * `sensParDefaut` : sens du premier clic (les dates et les scores commencent par le plus grand).
 */
export function EnTeteTri({ cle, tri, onTrier, sensParDefaut = "asc", nombre = false, children }) {
  const actif = tri?.cle === cle;
  return (
    <th scope="col" className={nombre ? "nombre" : undefined} aria-sort={actif ? SENS[tri.sens] : "none"}>
      <button type="button" className={`tri${actif ? " actif" : ""}`} onClick={() => onTrier(cle, sensParDefaut)}>
        {children}
        <svg className="tri-fleche" viewBox="0 0 24 24" aria-hidden="true">
          {!actif && <path d="M8 10l4-4 4 4M8 14l4 4 4-4" />}
          {actif && tri.sens === "asc" && <path d="M7 14l5-5 5 5" />}
          {actif && tri.sens === "desc" && <path d="M7 10l5 5 5-5" />}
        </svg>
      </button>
    </th>
  );
}

/** Précision honnête quand l'API a plus de lignes que le lot chargé. */
export function NoteLot({ total, charges, recherche = true }) {
  if (total <= charges) {
    return null;
  }
  return (
    <p className="meta">
      {total} résultats au total : tri et pages portent sur les {charges} premiers.
      {recherche && " Affinez la recherche pour voir les autres."}
    </p>
  );
}
