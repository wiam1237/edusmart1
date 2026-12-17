import { useAuth } from "../auth";
import { Niveau } from "../components/Avertissement";
import { CourbeEvolution } from "../components/Courbe";
import { Etat, Vide } from "../components/Etats";
import { Jauge } from "../components/Jauge";
import { Lien } from "../components/Lien";
import { Ecart, NoteEstimation } from "../components/Score";
import { useDonnees } from "../hooks/useDonnees";
import { formaterDate, formaterNombre } from "../lib/nombres";
import * as api from "../services/api";

async function chargerAccueil() {
  const stats = await api.statistiquesPersonnelles();
  const derniere = stats.evolution.at(-1);
  if (!derniere) {
    return { stats, prediction: null };
  }
  // Le détail de la dernière prédiction donne son conseil prioritaire.
  const prediction = await api.prediction(derniere.id);
  return { stats, prediction };
}

function phraseEvolution(variation) {
  if (variation == null) {
    return "C'est votre première prédiction. Refaites-en une quand vos habitudes changent pour suivre l'évolution.";
  }
  if (variation === 0) {
    return "Même score estimé qu'à la prédiction précédente.";
  }
  const sens = variation > 0 ? "plus haut" : "plus bas";
  return `Score estimé ${formaterNombre(Math.abs(variation), 1)} point${Math.abs(variation) >= 2 ? "s" : ""} ${sens} qu'à la prédiction précédente.`;
}

const PREMIERS_PAS = [
  {
    titre: "Répondez aux questions",
    texte: "Vos habitudes, votre parcours et votre bien-être, en 3 étapes courtes.",
  },
  {
    titre: "Lisez votre score",
    texte: "Un score estimé sur 100, ce qui pèse dessus et trois conseils.",
  },
  {
    titre: "Suivez vos progrès",
    texte: "Refaites une prédiction quand vos habitudes changent : la courbe apparaît.",
  },
];

function PremiersPas({ prenom }) {
  return (
    <section className="carte premiers-pas" aria-labelledby="titre-premiers-pas">
      <header className="carte-tete">
        <p className="carte-meta">Bienvenue, {prenom}</p>
        <h2 id="titre-premiers-pas">Votre premier score en 3 étapes</h2>
      </header>
      <ol className="pas">
        {PREMIERS_PAS.map((pas, index) => (
          <li key={pas.titre} className="pas-element">
            <span className="pas-numero" aria-hidden="true">
              {index + 1}
            </span>
            <div>
              <h3>{pas.titre}</h3>
              <p className="meta">{pas.texte}</p>
            </div>
          </li>
        ))}
      </ol>
      <div className="actions">
        <Lien vers="/predire" className="bouton bouton-grand">
          Commencer ma première prédiction
        </Lien>
        <span className="meta">Rien n&apos;est enregistré avant la dernière étape.</span>
      </div>
    </section>
  );
}

export function AccueilPage() {
  const { utilisateur } = useAuth();
  const etat = useDonnees(chargerAccueil);
  const prenom = utilisateur.nom_complet.trim().split(/\s+/)[0];

  return (
    <Etat etat={etat} titreErreur="Impossible de charger votre accueil" forme="resultat">
      {({ stats, prediction }) =>
        stats.nombre_predictions === 0 ? (
          <div className="pile">
            <PremiersPas prenom={prenom} />
          </div>
        ) : (
          <div className="pile">
            <div className="accueil-haut">
              <section className="carte accueil-score" aria-labelledby="titre-dernier">
                <header className="carte-tete">
                  <p className="carte-meta">Bonjour, {prenom}</p>
                  <h2 id="titre-dernier">Votre dernier score</h2>
                </header>
                <Jauge valeur={stats.dernier_score} />
                <p className="resultat-niveau visible">
                  <span className="meta">Niveau</span> <Niveau niveau={stats.dernier_niveau} />
                </p>
                <p className="meta centre">Calculé le {formaterDate(stats.derniere_prediction_le)}</p>
                <NoteEstimation />
                <div className="actions">
                  <Lien vers="/predire" className="bouton">
                    Nouvelle prédiction
                  </Lien>
                  {prediction && (
                    <Lien vers={`/predictions/${prediction.id}`} className="bouton secondaire">
                      Voir le détail
                    </Lien>
                  )}
                </div>
              </section>

              <section className="carte conseil-prioritaire" aria-labelledby="titre-conseil">
                <header className="carte-tete">
                  <p className="carte-meta">À travailler en premier</p>
                  <h2 id="titre-conseil">Conseil prioritaire</h2>
                </header>
                <ConseilPrioritaire prediction={prediction} />
              </section>
            </div>

            <div className="accueil-bas">
              <section className="carte" aria-labelledby="titre-evolution">
                <header className="carte-tete carte-tete-ligne">
                  <div>
                    <h2 id="titre-evolution">Évolution</h2>
                    <p className="meta">{phraseEvolution(stats.variation_depuis_precedente)}</p>
                  </div>
                  {stats.variation_depuis_precedente != null && (
                    <span className="gros">
                      <Ecart valeur={stats.variation_depuis_precedente} />
                    </span>
                  )}
                </header>
                <CourbeEvolution points={stats.evolution} />
                <Lien vers="/progres" className="bouton secondaire petit">
                  Voir mes progrès
                </Lien>
              </section>

              <section className="carte" aria-labelledby="titre-dernieres">
                <header className="carte-tete">
                  <h2 id="titre-dernieres">Dernières prédictions</h2>
                  <p className="meta">
                    {stats.nombre_predictions} prédiction{stats.nombre_predictions > 1 ? "s" : ""} au total.
                  </p>
                </header>
                <ul className="liste-predictions">
                  {stats.evolution
                    .slice(-4)
                    .reverse()
                    .map((point) => (
                      <li key={point.id}>
                        <Lien vers={`/predictions/${point.id}`} className="ligne-lien">
                          <span>{formaterDate(point.cree_le)}</span>
                          <strong className="nombre">{formaterNombre(point.score, 1)} / 100</strong>
                          <svg className="icone-svg" viewBox="0 0 24 24" aria-hidden="true">
                            <path d="M9 6l6 6-6 6" />
                          </svg>
                        </Lien>
                      </li>
                    ))}
                </ul>
                <Lien vers="/historique" className="bouton secondaire petit">
                  Tout l&apos;historique
                </Lien>
              </section>
            </div>
          </div>
        )
      }
    </Etat>
  );
}

function ConseilPrioritaire({ prediction }) {
  const conseil = prediction?.recommandations?.recommandations?.[0];
  if (!conseil) {
    return (
      <Vide action={{ vers: "/predire", libelle: "Nouvelle prédiction" }}>
        Votre dernière prédiction n&apos;a pas de conseil enregistré. Une nouvelle prédiction en proposera.
      </Vide>
    );
  }
  return (
    <div className="conseil-corps">
      <h3>{conseil.titre}</h3>
      <p>{conseil.conseil}</p>
      <p className="mention">{conseil.mention}</p>
      <Lien vers={`/predictions/${prediction.id}`} className="bouton secondaire">
        Voir tous les conseils
      </Lien>
    </div>
  );
}
