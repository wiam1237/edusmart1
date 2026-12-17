import { Niveau } from "../components/Avertissement";
import { CourbeEvolution } from "../components/Courbe";
import { Etat, Vide } from "../components/Etats";
import { Kpi } from "../components/Kpi";
import { useDonnees } from "../hooks/useDonnees";
import { formaterDate, formaterNombre } from "../lib/nombres";
import * as api from "../services/api";

/** Mes progrès : statistiques et courbe de l'étudiant (l'accueil montre seulement le dernier score). */
export function ProgresPage() {
  const etat = useDonnees(api.statistiquesPersonnelles);
  return (
    <Etat etat={etat} titreErreur="Impossible de charger vos progrès" forme="cartes">
      {(stats) =>
        stats.nombre_predictions === 0 ? (
          <Vide titre="Rien à suivre pour l'instant" action={{ vers: "/predire", libelle: "Faire une prédiction" }}>
            Vos progrès s&apos;affichent dès votre première prédiction. La courbe apparaît à partir de la deuxième.
          </Vide>
        ) : (
          <div className="pile">
            <section className="kpis" aria-label="Vos chiffres">
              <Kpi
                libelle="Prédictions"
                valeur={stats.nombre_predictions}
                detail={`depuis le ${formaterDate(stats.evolution[0]?.cree_le)}`}
              />
              <Kpi libelle="Score moyen" valeur={formaterNombre(stats.score_moyen, 1)} unite="/ 100" />
              <Kpi libelle="Meilleur score" valeur={formaterNombre(stats.meilleur_score, 1)} unite="/ 100" />
              <Kpi libelle="Score le plus bas" valeur={formaterNombre(stats.score_le_plus_bas, 1)} unite="/ 100" />
            </section>
            <section className="panel" aria-labelledby="titre-courbe">
              <header className="carte-tete carte-tete-ligne">
                <div>
                  <h2 id="titre-courbe">Vos scores dans le temps</h2>
                  <p className="meta">
                    {stats.evolution.length < stats.nombre_predictions
                      ? `Les ${stats.evolution.length} prédictions les plus récentes, de la plus ancienne à la plus récente.`
                      : "De la plus ancienne à la plus récente."}
                  </p>
                </div>
                <p className="meta">
                  Niveau actuel <Niveau niveau={stats.dernier_niveau} />
                </p>
              </header>
              <CourbeEvolution points={stats.evolution} />
              <p className="note-estimation">{stats.avertissement}</p>
            </section>
          </div>
        )
      }
    </Etat>
  );
}
