import { useState } from "react";

import { formaterDate, formaterNombre } from "../lib/nombres";

const LARGEUR = 640;
const HAUTEUR = 240;
const GAUCHE = 44;
const DROITE = 16;
const HAUT = 16;
const BAS = 34;
const JOUR = new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "short" });

/** Bas de l'axe : une dizaine sous le score le plus bas, pour lire les écarts sans les grossir à l'excès. */
function basDeLAxe(points) {
  const minimum = Math.min(...points.map((point) => point.score));
  return Math.max(0, Math.floor((minimum - 5) / 10) * 10);
}

/**
 * Scores (sur 100) dans le temps, de la plus ancienne prédiction à la plus récente.
 * La ligne se dessine de gauche à droite ; survol, toucher ou flèches du clavier : bulle date et score.
 */
export function CourbeEvolution({ points }) {
  const [choisi, setChoisi] = useState(null);
  if (!points?.length) {
    return <p>Aucune prédiction enregistrée pour tracer une évolution.</p>;
  }
  if (points.length === 1) {
    return (
      <p>
        Une seule prédiction : {formaterNombre(points[0].score, 1)} / 100. La courbe apparaît à partir de la deuxième.
      </p>
    );
  }
  const bas = basDeLAxe(points);
  const graduations = [];
  for (let valeur = bas; valeur <= 100; valeur += bas >= 50 ? 10 : 25) {
    graduations.push(valeur);
  }
  const x = (index) => GAUCHE + (index / (points.length - 1)) * (LARGEUR - GAUCHE - DROITE);
  const y = (score) => HAUT + (1 - (score - bas) / (100 - bas)) * (HAUTEUR - HAUT - BAS);
  const premier = points[0];
  const dernier = points.at(-1);
  const resume = `${points.length} prédictions, de ${formaterNombre(premier.score, 1)} à ${formaterNombre(
    dernier.score,
    1,
  )} sur 100, du ${formaterDate(premier.cree_le)} au ${formaterDate(dernier.cree_le)}.`;
  const trace = points.map((point, index) => `${index ? "L" : "M"}${x(index)} ${y(point.score)}`).join(" ");
  const aire = `${trace} L${x(points.length - 1)} ${HAUTEUR - BAS} L${x(0)} ${HAUTEUR - BAS} Z`;
  const point = choisi == null ? null : points[choisi];
  const etiquettes = points.length > 6 ? [0, Math.floor((points.length - 1) / 2), points.length - 1] : points.map((_, i) => i);

  function survoler(event) {
    const cadre = event.currentTarget.getBoundingClientRect();
    const position = ((event.clientX - cadre.left) / cadre.width) * LARGEUR;
    const index = Math.round(((position - GAUCHE) / (LARGEUR - GAUCHE - DROITE)) * (points.length - 1));
    setChoisi(Math.max(0, Math.min(points.length - 1, index)));
  }

  function touche(event) {
    if (event.key === "ArrowRight" || event.key === "ArrowLeft") {
      event.preventDefault();
      const pas = event.key === "ArrowRight" ? 1 : -1;
      setChoisi((courant) => Math.max(0, Math.min(points.length - 1, (courant ?? (pas > 0 ? -1 : points.length)) + pas)));
    } else if (event.key === "Home" || event.key === "End") {
      event.preventDefault();
      setChoisi(event.key === "Home" ? 0 : points.length - 1);
    } else if (event.key === "Escape") {
      setChoisi(null);
    }
  }

  return (
    <figure className="courbe-figure">
      <div className="courbe-zone">
        <svg
          className="courbe"
          viewBox={`0 0 ${LARGEUR} ${HAUTEUR}`}
          role="img"
          aria-label={`Évolution des scores : ${resume} Flèches gauche et droite pour lire chaque point.`}
          tabIndex={0}
          onPointerMove={survoler}
          onPointerDown={survoler}
          onPointerLeave={() => setChoisi(null)}
          onKeyDown={touche}
          onBlur={() => setChoisi(null)}
        >
          {graduations.map((graduation) => (
            <g key={graduation}>
              <line className="courbe-grille" x1={GAUCHE} x2={LARGEUR - DROITE} y1={y(graduation)} y2={y(graduation)} />
              <text className="courbe-axe" x={GAUCHE - 10} y={y(graduation) + 4} textAnchor="end">
                {graduation}
              </text>
            </g>
          ))}
          {etiquettes.map((index) => (
            <text
              key={points[index].id}
              className="courbe-axe"
              x={x(index)}
              y={HAUTEUR - 10}
              textAnchor={index === 0 ? "start" : index === points.length - 1 ? "end" : "middle"}
            >
              {JOUR.format(new Date(points[index].cree_le))}
            </text>
          ))}
          <path className="courbe-aire" d={aire} />
          <path className="courbe-ligne" d={trace} pathLength="1" />
          {point && (
            <line className="courbe-repere" x1={x(choisi)} x2={x(choisi)} y1={HAUT} y2={HAUTEUR - BAS} />
          )}
          {points.map((p, index) => (
            <circle
              key={p.id}
              className={`courbe-point${index === choisi ? " choisi" : ""}`}
              cx={x(index)}
              cy={y(p.score)}
              r={index === choisi ? 6 : 4}
              style={{ "--retard": `${200 + (index / (points.length - 1)) * 700}ms` }}
            />
          ))}
        </svg>
        {point && (
          <div
            className="courbe-bulle"
            style={{
              left: `${Math.min(86, Math.max(14, (x(choisi) / LARGEUR) * 100))}%`,
              top: `${(y(point.score) / HAUTEUR) * 100}%`,
            }}
            aria-live="polite"
          >
            <strong>{formaterNombre(point.score, 1)} / 100</strong>
            <span>{formaterDate(point.cree_le)}</span>
          </div>
        )}
      </div>
      <figcaption className="meta">
        Score sur 100 (axe vertical), date de la prédiction (axe horizontal). {resume}
      </figcaption>
    </figure>
  );
}
