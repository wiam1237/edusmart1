import { Avertissement } from "../../components/Avertissement";
import { Repartition } from "../../components/Barres";
import { Etat } from "../../components/Etats";
import { Kpi } from "../../components/Kpi";
import { ScoreParTranche } from "../../components/Tranches";
import { useDonnees } from "../../hooks/useDonnees";
import { formaterNombre } from "../../lib/nombres";
import { libelleVariable } from "../../lib/variables";
import * as api from "../../services/api";

/** Indicateurs de l'enquête qui a servi à entraîner le modèle (ou de l'import recalculé). */
export function EnquetePage() {
  const etat = useDonnees(api.indicateurs);
  return (
    <Etat etat={etat} titreErreur="Impossible de charger les indicateurs de l'enquête" forme="cartes">
      {({ source, avertissement, indicateurs }) => {
        const facteurs = indicateurs.facteurs_les_plus_associes ?? [];
        const maximum = Math.max(...facteurs.map((facteur) => Math.abs(facteur.correlation)), 0.01);
        return (
          <div className="pile">
            <section className="panel" aria-labelledby="titre-indicateurs">
              <h2 id="titre-indicateurs">Indicateurs</h2>
              <p className="meta-source">
                Source : {source.type === "jeu_importe" ? `fichier importé n° ${source.import_id}` : "enquête de référence"},{" "}
                {source.lignes} étudiants.
              </p>
              <div className="kpis kpis-compacts">
                <Kpi libelle="Étudiants analysés" valeur={formaterNombre(indicateurs.nombre_etudiants_analyses, 0)} />
                <Kpi libelle="Score moyen" valeur={formaterNombre(indicateurs.score_moyen_productivite, 1)} unite="/ 100" />
                <Kpi libelle="Heures d'étude" valeur={formaterNombre(indicateurs.moyenne_heures_etude, 1)} unite="h" detail="par jour, en moyenne" />
                <Kpi libelle="Réseaux sociaux" valeur={formaterNombre(indicateurs.moyenne_heures_reseaux, 1)} unite="h" detail="par jour, en moyenne" />
                <Kpi libelle="Présence en cours" valeur={formaterNombre(indicateurs.moyenne_presence, 1)} unite="%" detail="en moyenne" />
              </div>
              <h3>Niveaux de productivité</h3>
              <Repartition bloc={indicateurs.repartition_niveaux_productivite} />
              <Avertissement>{avertissement}</Avertissement>
            </section>

            <section className="panel" aria-labelledby="titre-habitude">
              <h2 id="titre-habitude">Score moyen selon l&apos;habitude</h2>
              <ScoreParTranche tranches={indicateurs.score_par_tranche} />
            </section>

            <section className="panel" aria-labelledby="titre-facteurs">
              <h2 id="titre-facteurs">Facteurs associés au score</h2>
              <p className="meta">
                Corrélation avec le score (de −1 à 1). Une association n&apos;est pas une cause.
              </p>
              <ul className="barres">
                {facteurs.map((facteur) => (
                  <li key={facteur.variable}>
                    <div className="barre-legende">
                      <span>{libelleVariable(facteur.variable)}</span>
                      <strong>{formaterNombre(facteur.correlation, 2)}</strong>
                    </div>
                    <div className="barre-piste" aria-hidden="true">
                      <span
                        className={`barre-remplissage ${facteur.correlation >= 0 ? "positive" : "negative"}`}
                        style={{ width: `${(Math.abs(facteur.correlation) / maximum) * 100}%` }}
                      />
                    </div>
                    <p className="barre-detail">
                      {facteur.correlation >= 0 ? "Va avec un score plus haut." : "Va avec un score plus bas."}
                    </p>
                  </li>
                ))}
              </ul>
            </section>
          </div>
        );
      }}
    </Etat>
  );
}
