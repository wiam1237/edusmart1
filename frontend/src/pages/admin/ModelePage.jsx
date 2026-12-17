import { BarresImportance } from "../../components/Barres";
import { Etat } from "../../components/Etats";
import { Kpi } from "../../components/Kpi";
import { useDonnees } from "../../hooks/useDonnees";
import { formaterDate, formaterNombre } from "../../lib/nombres";
import * as api from "../../services/api";

/** Chiffres lus par l'API dans les fichiers JSON de models/ : rien n'est inventé ici. */
export function ModelePage() {
  const etat = useDonnees(api.rapportModele);
  return (
    <Etat etat={etat} titreErreur="Impossible de charger le rapport du modèle" forme="cartes">
      {(rapport) => <Rapport rapport={rapport} />}
    </Etat>
  );
}

/** Les 6 étapes de la démarche, chacune avec un vrai chiffre du rapport. */
function etapesDemarche(rapport, retenu) {
  const { lignes, modele_choisi: choisi, variables_ecartees: ecartees, modeles, importance } = rapport;
  const total = lignes.entrainement + lignes.validation;
  const premiere = importance[0];
  return [
    { titre: "Données", valeur: formaterNombre(total, 0), detail: "étudiants de l'enquête" },
    {
      titre: "Nettoyage et sélection",
      valeur: `${choisi.variables.length} variables`,
      detail: `gardées sur ${choisi.variables.length + ecartees.length}`,
    },
    {
      titre: "Séparation",
      valeur: `${formaterNombre(lignes.entrainement, 0)} / ${formaterNombre(lignes.validation, 0)}`,
      detail: "entraînement / validation",
    },
    { titre: `${modeles.length} modèles`, valeur: "comparés", detail: "en validation croisée" },
    {
      titre: "Choix",
      valeur: choisi.libelle,
      detail: retenu ? `erreur moyenne ${formaterNombre(retenu.mae, 2)} pts` : "",
      accent: true,
    },
    {
      titre: "Explication",
      valeur: premiere ? `${formaterNombre(premiere.part_pourcent, 1)} %` : "—",
      detail: premiere ? `des écarts : ${premiere.libelle.toLowerCase()}` : "",
    },
  ];
}

function Demarche({ etapes }) {
  return (
    <ol className="demarche" aria-label="Démarche, de la donnée à l'explication">
      {etapes.map((etape, index) => (
        <li
          key={etape.titre}
          className={`demarche-etape${etape.accent ? " accent" : ""}`}
          style={{ "--i": index }}
        >
          <span className="demarche-numero" aria-hidden="true">
            {index + 1}
          </span>
          <span className="demarche-titre">{etape.titre}</span>
          <strong className="demarche-valeur nombre">{etape.valeur}</strong>
          <span className="demarche-detail">{etape.detail}</span>
        </li>
      ))}
    </ol>
  );
}

/**
 * Erreur en validation croisée de chaque modèle (point) et écart entre plis (trait).
 * Zone ombrée : du meilleur à « meilleur + un écart-type » — les modèles dedans sont jugés quasi égaux,
 * et le plus simple d'entre eux est retenu (règle du rapport).
 */
function ChoixValidationCroisee({ modeles }) {
  const meilleur = modeles[0];
  const limite = meilleur.rmse_validation_croisee + meilleur.rmse_validation_croisee_ecart_type;
  const bornes = modeles.flatMap((m) => [
    m.rmse_validation_croisee - m.rmse_validation_croisee_ecart_type,
    m.rmse_validation_croisee + m.rmse_validation_croisee_ecart_type,
  ]);
  const minimum = Math.floor(Math.min(...bornes));
  const maximum = Math.ceil(Math.max(...bornes));
  const position = (valeur) => `${((valeur - minimum) / (maximum - minimum)) * 100}%`;
  const graduations = [];
  for (let valeur = minimum; valeur <= maximum; valeur += 1) {
    graduations.push(valeur);
  }
  return (
    <figure className="intervalles">
      <div className="intervalles-corps">
      <div className="intervalles-grille" aria-hidden="true">
        <span
          className="intervalles-zone"
          style={{ left: position(meilleur.rmse_validation_croisee), width: `calc(${position(limite)} - ${position(meilleur.rmse_validation_croisee)})` }}
        />
      </div>
      <ul className="intervalles-liste">
        {modeles.map((modele, index) => {
          const bas = modele.rmse_validation_croisee - modele.rmse_validation_croisee_ecart_type;
          const haut = modele.rmse_validation_croisee + modele.rmse_validation_croisee_ecart_type;
          return (
            <li key={modele.nom} className={modele.retenu ? "retenu" : undefined} style={{ "--i": index }}>
              <span className="intervalles-nom">
                {modele.libelle}
                {modele.retenu && <span className="pastille niveau-eleve">retenu</span>}
              </span>
              <span className="intervalles-piste" aria-hidden="true">
                <span className="intervalles-trait" style={{ left: position(bas), width: `calc(${position(haut)} - ${position(bas)})` }} />
                <span className="intervalles-point" style={{ left: position(modele.rmse_validation_croisee) }} />
              </span>
              <span className="intervalles-valeur nombre">
                {formaterNombre(modele.rmse_validation_croisee, 2)}
                <small> ± {formaterNombre(modele.rmse_validation_croisee_ecart_type, 2)}</small>
              </span>
            </li>
          );
        })}
      </ul>
      </div>
      <div className="intervalles-axe" aria-hidden="true">
        {graduations.map((valeur) => (
          <span key={valeur} style={{ left: position(valeur) }}>
            {valeur}
          </span>
        ))}
      </div>
      <figcaption className="meta">
        Erreur RMSE en validation croisée, en points sur 100 (plus à gauche = mieux). Le trait couvre un écart-type
        entre plis. Zone verte : jusqu&apos;à {formaterNombre(limite, 2)}, la limite des modèles jugés quasi égaux au
        meilleur ({meilleur.libelle}).
      </figcaption>
    </figure>
  );
}

function Rapport({ rapport }) {
  const choisi = rapport.modele_choisi;
  const retenu = rapport.modeles.find((modele) => modele.retenu);
  const maeMax = Math.max(...rapport.modeles.map((modele) => modele.mae));
  return (
    <div className="pile">
      <section className="panel" aria-labelledby="titre-demarche">
        <header className="carte-tete">
          <h2 id="titre-demarche">La démarche</h2>
          <p className="meta">
            De l&apos;enquête au modèle utilisé par l&apos;application.
            {choisi.date_entrainement && ` Entraîné le ${formaterDate(choisi.date_entrainement)}.`}
          </p>
        </header>
        <Demarche etapes={etapesDemarche(rapport, retenu)} />
      </section>

      {retenu && (
        <section className="kpis kpis-grands" aria-label={`Performance de ${choisi.libelle} en validation`}>
          <Kpi libelle="Modèle utilisé" valeur={choisi.libelle} accent />
          <Kpi libelle="Erreur moyenne (MAE)" valeur={formaterNombre(retenu.mae, 2)} unite="pts" detail="sur 100, en validation" />
          <Kpi libelle="R²" valeur={formaterNombre(retenu.r2, 2)} detail="part de la variation expliquée" />
          <Kpi
            libelle="Validation"
            valeur={formaterNombre(rapport.lignes.validation, 0)}
            detail={`étudiants mis de côté (entraînement : ${formaterNombre(rapport.lignes.entrainement, 0)})`}
          />
        </section>
      )}

      <div className="grille-deux grille-modele">
        <section className="panel" aria-labelledby="titre-mae">
          <header className="carte-tete">
            <h2 id="titre-mae">Erreur moyenne des 4 modèles</h2>
            <p className="meta">MAE en validation, en points sur 100. Plus court = mieux.</p>
          </header>
          <ul className="comparaison-modeles">
            {rapport.modeles.map((modele, index) => (
              <li key={modele.nom} className={modele.retenu ? "retenu" : undefined} style={{ "--i": index }}>
                <span className="comparaison-nom">{modele.libelle}</span>
                <span className="comparaison-piste" aria-hidden="true">
                  <span className="comparaison-barre" style={{ width: `${(modele.mae / maeMax) * 100}%` }} />
                </span>
                <strong className="nombre">{formaterNombre(modele.mae, 2)}</strong>
              </li>
            ))}
          </ul>
        </section>

        <section className="panel" aria-labelledby="titre-choix">
          <header className="carte-tete">
            <h2 id="titre-choix">Pourquoi {choisi.libelle}</h2>
            <p className="meta">{rapport.raison_du_choix.regle}</p>
          </header>
          <ChoixValidationCroisee modeles={rapport.modeles} />
          <p>
            Plus faible erreur : {rapport.raison_du_choix.meilleure_rmse_validation_croisee}. Quasi égaux :{" "}
            {rapport.raison_du_choix.quasi_egaux.join(", ")}. Le plus simple est retenu : <strong>{choisi.libelle}</strong>.
          </p>
        </section>
      </div>

      <section className="panel" aria-labelledby="titre-comparaison">
        <header className="carte-tete">
          <h2 id="titre-comparaison">Tous les chiffres</h2>
          <p className="meta">Classés par erreur en validation croisée, de la plus faible à la plus forte.</p>
        </header>
        <div className="tableau-defilant">
          <table className="tableau">
            <caption className="sr">Comparaison des modèles</caption>
            <thead>
              <tr>
                <th scope="col">Modèle</th>
                <th scope="col" className="nombre">MAE</th>
                <th scope="col" className="nombre">RMSE</th>
                <th scope="col" className="nombre">R²</th>
                <th scope="col" className="nombre">RMSE validation croisée</th>
                <th scope="col" className="nombre">R² sans la note précédente</th>
              </tr>
            </thead>
            <tbody>
              {rapport.modeles.map((modele) => (
                <tr key={modele.nom} className={modele.retenu ? "ligne-retenue" : undefined}>
                  <th scope="row">
                    {modele.libelle}
                    {modele.retenu && <span className="pastille niveau-eleve">retenu</span>}
                  </th>
                  <td className="nombre">{formaterNombre(modele.mae, 2)}</td>
                  <td className="nombre">{formaterNombre(modele.rmse, 2)}</td>
                  <td className="nombre">{formaterNombre(modele.r2, 2)}</td>
                  <td className="nombre">
                    {formaterNombre(modele.rmse_validation_croisee, 2)} ±{" "}
                    {formaterNombre(modele.rmse_validation_croisee_ecart_type, 2)}
                  </td>
                  <td className="nombre">{formaterNombre(modele.r2_sans_note_precedente, 2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="meta">MAE et RMSE : erreur en points sur 100 (plus bas = mieux). R² : de 0 à 1 (plus haut = mieux).</p>
      </section>

      <div className="grille-deux">
        <section className="panel" aria-labelledby="titre-importance">
          <header className="carte-tete">
            <h2 id="titre-importance">Importance des variables</h2>
            <p className="meta">Part de chaque variable dans les écarts de score calculés par le modèle.</p>
          </header>
          <BarresImportance variables={rapport.importance} retard={300} />
        </section>

        <section className="panel" aria-labelledby="titre-ecartees">
          <header className="carte-tete">
            <h2 id="titre-ecartees">Variables écartées</h2>
            <p className="meta">Non utilisées par le modèle.</p>
          </header>
          <ul className="liste-points">
            {rapport.variables_ecartees.map((variable) => (
              <li key={variable.variable}>
                <strong>{variable.libelle}</strong> : {variable.raison}
              </li>
            ))}
          </ul>
          <h3>Limites</h3>
          <ul className="liste-points">
            {rapport.limites.map((limite) => (
              <li key={limite}>{limite}</li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  );
}
