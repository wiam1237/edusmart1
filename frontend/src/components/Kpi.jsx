/** Grand chiffre d'un tableau de bord : libellé, valeur (chiffres alignés), unité et précision. */
export function Kpi({ libelle, valeur, unite, detail, accent = false }) {
  return (
    <article className={`kpi${accent ? " kpi-accent" : ""}`}>
      <span className="kpi-libelle">{libelle}</span>
      <strong className="kpi-valeur nombre">
        {valeur}
        {unite && <small> {unite}</small>}
      </strong>
      {detail && <small className="kpi-detail">{detail}</small>}
    </article>
  );
}
