import { formaterNombre, signe } from "../lib/nombres";

function points(valeur) {
  return Math.abs(valeur) >= 2 ? "pts" : "pt";
}

/**
 * Facteurs du score, de part et d'autre d'un axe central : à droite ce qui fait monter le score,
 * à gauche ce qui le fait baisser. Les barres se déploient depuis le centre (`retard` en ms).
 */
export function BarresContribution({ contributions, retard = 0 }) {
  if (!contributions?.length) {
    return <p>Aucune contribution enregistrée.</p>;
  }
  const maximum = Math.max(...contributions.map((item) => Math.abs(item.contribution)), 0.01);
  return (
    <div className="divergent">
      <div className="divergent-legende" aria-hidden="true">
        <span className="baisse">Fait baisser le score</span>
        <span className="hausse">Fait monter le score</span>
      </div>
      <ul className="divergent-liste">
        {contributions.map((item, index) => {
          const part = (Math.abs(item.contribution) / maximum) * 50;
          const sens = item.contribution >= 0 ? "positive" : "negative";
          return (
            <li key={item.variable} className="divergent-ligne" style={{ "--retard": `${retard + index * 60}ms` }}>
              <span className="divergent-libelle">{item.libelle}</span>
              <span className="divergent-piste" aria-hidden="true">
                <span className={`divergent-barre ${sens}`} style={{ width: `${part}%` }} />
              </span>
              <strong className={`divergent-valeur ${sens}`}>
                {signe(item.contribution)} {points(item.contribution)}
              </strong>
              {item.explication && <span className="divergent-detail">{item.explication}</span>}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

/** Part de chaque variable dans les écarts de score (page Modèle), barres qui se déploient. */
export function BarresImportance({ variables, retard = 0 }) {
  if (!variables?.length) {
    return null;
  }
  const maximum = Math.max(...variables.map((item) => item.part_pourcent), 1);
  return (
    <ul className="barres">
      {variables.map((item, index) => (
        <li key={item.variable} style={{ "--retard": `${retard + index * 60}ms` }}>
          <div className="barre-legende">
            <span>
              {item.rang}. {item.libelle}
            </span>
            <strong className="nombre">{formaterNombre(item.part_pourcent, 1)} %</strong>
          </div>
          <div className="barre-piste" aria-hidden="true">
            <span className="barre-remplissage positive" style={{ width: `${(item.part_pourcent / maximum) * 100}%` }} />
          </div>
          <p className="barre-detail">{item.sens}</p>
        </li>
      ))}
    </ul>
  );
}

export function Repartition({ bloc }) {
  if (!bloc?.niveaux?.length) {
    return null;
  }
  return (
    <div className="repartition" aria-label="Répartition">
      {bloc.niveaux.map((niveau) => (
        <div key={niveau.niveau} className={`part niveau-${niveau.niveau}`} style={{ flexGrow: niveau.effectif }}>
          <span>
            {niveau.niveau === "eleve" ? "élevé" : niveau.niveau} {formaterNombre(niveau.pourcentage, 1)} %
          </span>
        </div>
      ))}
    </div>
  );
}
