/** Pages précédente / suivante d'une liste paginée par l'API ({ page, pages }). */
export function Pagination({ page, onChanger }) {
  if (!page || page.pages <= 1) {
    return null;
  }
  return (
    <nav className="pagination" aria-label="Pages">
      <button type="button" className="secondaire" disabled={page.page <= 1} onClick={() => onChanger(page.page - 1)}>
        Page précédente
      </button>
      <span>
        Page {page.page} sur {page.pages}
      </span>
      <button
        type="button"
        className="secondaire"
        disabled={page.page >= page.pages}
        onClick={() => onChanger(page.page + 1)}
      >
        Page suivante
      </button>
    </nav>
  );
}
