import { Avertissement } from "../../components/Avertissement";
import { Repartition } from "../../components/Barres";
import { Etat, Vide } from "../../components/Etats";
import { Kpi } from "../../components/Kpi";
import { Lien } from "../../components/Lien";
import { useDonnees } from "../../hooks/useDonnees";
import { formaterDate, formaterNombre } from "../../lib/nombres";
import { versRepartition } from "../../lib/variables";
import * as api from "../../services/api";

const JOURS = new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "short", timeZone: "UTC" });

export function VueEnsemblePage() {
  const statistiques = useDonnees(api.statistiquesPlateforme);
  return (
    <div className="pile">
      <Etat etat={statistiques} titreErreur="Impossible de charger les statistiques" forme="cartes">
        {(stats) => <Statistiques stats={stats} />}
      </Etat>
      <HabitudesAgregees />
    </div>
  );
}

function ActiviteJours({ jours }) {
  const maximum = Math.max(...jours.map((point) => point.predictions), 1);
  const total = jours.reduce((somme, point) => somme + point.predictions, 0);
  return (
    <figure className="activite">
      <div className="activite-zone">
        <span className="activite-axe" aria-hidden="true">
          <span>{maximum}</span>
          <span>0</span>
        </span>
        <ul className="barres-jours" aria-label={`Prédictions par jour sur 14 jours : ${total} au total`}>
          {jours.map((point, index) => {
            const date = JOURS.format(new Date(`${point.jour}T00:00:00Z`));
            return (
              <li key={point.jour} style={{ "--i": index }} tabIndex={0} aria-label={`${date} : ${point.predictions} prédiction${point.predictions > 1 ? "s" : ""}`}>
                <span className="barre-jour" style={{ height: `${(point.predictions / maximum) * 100}%` }} />
                <span className="barre-jour-bulle" aria-hidden="true">
                  {date} : <strong>{point.predictions}</strong> prédiction{point.predictions > 1 ? "s" : ""}
                </span>
                <small aria-hidden="true">{(jours.length - 1 - index) % 3 === 0 ? date : ""}</small>
              </li>
            );
          })}
        </ul>
      </div>
      <figcaption className="meta">Nombre de prédictions par jour. Survolez ou parcourez les barres au clavier.</figcaption>
    </figure>
  );
}

function Statistiques({ stats }) {
  const { comptes, predictions, niveaux_utilisateurs: niveaux, activite } = stats;
  const etudiants = comptes.par_role.etudiant ?? { total: 0, actifs: 0 };
  const faibles = niveaux.repartition.faible?.nombre ?? 0;

  return (
    <>
      <section className="kpis kpis-grands" aria-label="En chiffres">
        <Kpi libelle="Comptes" valeur={comptes.total} detail={`${comptes.actifs} actifs, ${comptes.inactifs} désactivés`} />
        <Kpi libelle="Étudiants" valeur={etudiants.total} detail={`${etudiants.actifs} actifs`} />
        <Kpi
          libelle="Prédictions"
          valeur={predictions.total}
          detail={`par ${predictions.utilisateurs_avec_prediction} compte${predictions.utilisateurs_avec_prediction > 1 ? "s" : ""}`}
        />
        <Kpi
          libelle="Score moyen"
          valeur={predictions.score_moyen == null ? "—" : formaterNombre(predictions.score_moyen, 1)}
          unite={predictions.score_moyen == null ? "" : "/ 100"}
          detail="toutes prédictions"
          accent
        />
      </section>
      <p className="meta-source">{stats.avertissement}</p>

      <div className="grille-deux">
        <section className="panel" aria-labelledby="titre-activite">
          <header className="carte-tete carte-tete-ligne">
            <div>
              <h2 id="titre-activite">Activité des 14 derniers jours</h2>
              <p className="meta">Dernière prédiction : {formaterDate(activite.derniere_prediction_le)}</p>
            </div>
          </header>
          <div className="kpis kpis-compacts">
            <Kpi
              libelle="7 derniers jours"
              valeur={activite["7_jours"].predictions}
              detail={`prédictions, ${activite["7_jours"].utilisateurs_actifs} compte${activite["7_jours"].utilisateurs_actifs > 1 ? "s" : ""} actif${activite["7_jours"].utilisateurs_actifs > 1 ? "s" : ""}`}
            />
            <Kpi
              libelle="30 derniers jours"
              valeur={activite["30_jours"].predictions}
              detail={`prédictions, ${activite["30_jours"].nouveaux_comptes} nouveau${activite["30_jours"].nouveaux_comptes > 1 ? "x" : ""} compte${activite["30_jours"].nouveaux_comptes > 1 ? "s" : ""}`}
            />
          </div>
          <ActiviteJours jours={activite.predictions_par_jour} />
        </section>

        <section className="panel" aria-labelledby="titre-niveaux">
          <header className="carte-tete">
            <h2 id="titre-niveaux">Niveaux des étudiants</h2>
            <p className="meta">
              Dernière prédiction de chaque compte ({niveaux.utilisateurs} compte{niveaux.utilisateurs > 1 ? "s" : ""}).
            </p>
          </header>
          {niveaux.utilisateurs === 0 ? (
            <Vide>Aucune prédiction enregistrée pour l&apos;instant.</Vide>
          ) : (
            <>
              <Repartition bloc={versRepartition(niveaux.repartition)} />
              <ul className="niveaux-liste">
                {[
                  ["faible", "Faible"],
                  ["moyen", "Moyen"],
                  ["eleve", "Élevé"],
                ].map(([code, libelle]) => (
                  <li key={code}>
                    <span className={`pastille niveau-${code}`}>{libelle}</span>
                    <strong className="nombre">{niveaux.repartition[code]?.nombre ?? 0}</strong>
                  </li>
                ))}
              </ul>
              {faibles > 0 && (
                <Lien vers="/admin/accompagnement" className="bouton secondaire">
                  {faibles > 1 ? `Voir les ${faibles} comptes à accompagner` : "Voir le compte à accompagner"}
                </Lien>
              )}
            </>
          )}
        </section>
      </div>
    </>
  );
}

function HabitudesAgregees() {
  const etat = useDonnees(api.indicateurs);
  return (
    <section className="panel" aria-labelledby="titre-habitudes">
      <h2 id="titre-habitudes">Sommeil et concentration déclarés</h2>
      <Etat etat={etat} titreErreur="Impossible de charger ces moyennes">
        {({ habitudes_plateforme: bloc }) =>
          bloc.moyenne_heures_sommeil == null ? (
            <p>
              Ces moyennes s&apos;affichent à partir de {bloc.utilisateurs_minimum} comptes ayant fait une prédiction (
              {bloc.utilisateurs} aujourd&apos;hui), pour ne jamais révéler la réponse d&apos;une personne.
            </p>
          ) : (
            <>
              <p className="meta">
                Dernière saisie de chaque compte, {bloc.utilisateurs} comptes. Ces habitudes ne servent pas au calcul du
                score.
              </p>
              <div className="kpis kpis-compacts">
                <Kpi libelle="Sommeil moyen" valeur={formaterNombre(bloc.moyenne_heures_sommeil, 1)} unite="h" detail="par nuit" />
              </div>
              <h3>Niveaux de concentration</h3>
              <Repartition bloc={bloc.repartition_niveaux_concentration} />
              <Avertissement>Moyennes déclaratives, sans lien de cause avec le score.</Avertissement>
            </>
          )
        }
      </Etat>
    </section>
  );
}
