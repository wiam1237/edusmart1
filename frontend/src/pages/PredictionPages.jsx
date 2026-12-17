import { useEffect, useMemo, useRef, useState } from "react";

import { Avertissement, MessageErreur, Niveau } from "../components/Avertissement";
import { BarresContribution } from "../components/Barres";
import { Chargement, Etat, Vide } from "../components/Etats";
import { Jauge } from "../components/Jauge";
import { Lien } from "../components/Lien";
import { Recommandations } from "../components/Recommandations";
import { Ecart, NoteEstimation } from "../components/Score";
import { useConfirmer } from "../hooks/useConfirmer";
import { useDonnees } from "../hooks/useDonnees";
import { useNotifier } from "../hooks/useNotifier";
import { DUREE_SCORE_MS, mouvementReduit } from "../lib/animation";
import { formaterDate, formaterNombre, formaterValeur } from "../lib/nombres";
import {
  erreurChamp,
  nombreSaisi,
  precedenteDans,
  saisieCompatible,
  uniteLisible,
  valeursModifiees,
} from "../lib/predictions";
import { useNavigation } from "../navigation";
import * as api from "../services/api";

// Les 3 étapes du formulaire. Un champ absent de cette liste va dans la dernière étape.
const ETAPES = [
  {
    titre: "Habitudes",
    detail: "Une journée ou un semestre typique.",
    noms: ["heures_etude", "heures_reseaux", "presence", "devoirs_a_temps"],
  },
  {
    titre: "Parcours",
    detail: "Ce que vous avez déjà validé.",
    noms: ["sgpa_precedent", "semestre", "credits"],
  },
  {
    titre: "Bien-être",
    detail: "Ces réponses servent seulement aux conseils : elles ne changent pas le score.",
    noms: ["sommeil", "stress", "concentration"],
  },
];

function decouperEnEtapes(champs) {
  const etapes = ETAPES.map((etape) => ({
    ...etape,
    champs: etape.noms.map((nom) => champs.find((champ) => champ.nom === nom)).filter(Boolean),
  }));
  const connus = new Set(ETAPES.flatMap((etape) => etape.noms));
  etapes.at(-1).champs.push(...champs.filter((champ) => !connus.has(champ.nom)));
  return etapes.filter((etape) => etape.champs.length > 0);
}

function Usage({ champ }) {
  return champ.source === "modele" ? (
    <span className="usage usage-score">Sert au score</span>
  ) : (
    <span className="usage usage-conseil">Sert aux conseils</span>
  );
}

function Champ({ champ, valeur, erreur, onChange }) {
  const nombre = nombreSaisi(valeur);
  const hors =
    !erreur &&
    champ.minimum_observe != null &&
    String(valeur ?? "").trim() !== "" &&
    Number.isFinite(nombre) &&
    (nombre < champ.minimum_observe || nombre > champ.maximum_observe);
  const unite = uniteLisible(champ.unite);
  const aide = `${champ.nom}-aide`;
  const message = `${champ.nom}-erreur`;
  return (
    <div className="champ">
      <div className="champ-tete">
        <label htmlFor={champ.nom}>{champ.libelle}</label>
        <Usage champ={champ} />
      </div>
      <div className={`saisie-unite${erreur ? " invalide" : ""}`}>
        <input
          id={champ.nom}
          name={champ.nom}
          type="text"
          inputMode="decimal"
          autoComplete="off"
          value={valeur ?? ""}
          aria-invalid={erreur ? "true" : undefined}
          aria-describedby={erreur ? `${aide} ${message}` : aide}
          onChange={(event) => onChange(event.target.value)}
        />
        {unite && <span className="unite">{unite}</span>}
      </div>
      {erreur ? (
        <small id={message} className="erreur-champ">
          {erreur}
        </small>
      ) : null}
      <small id={aide} className="aide">
        {champ.aide ? `${champ.aide} ` : ""}
        De {formaterValeur(champ.minimum)} à {formaterValeur(champ.maximum)}
        {unite ? `\u00a0${unite}` : ""}.
      </small>
      {hors && <small className="aide">Valeur peu courante : l&apos;estimation sera moins fiable.</small>}
    </div>
  );
}

async function chargerFormulaire() {
  const [schema, page] = await Promise.all([api.schemaPrediction(), api.historique(1, 1)]);
  // La dernière saisie est reprise : il ne reste qu'à mettre à jour ce qui a changé.
  const derniere = page.elements[0]?.saisie;
  const reprise = Boolean(derniere) && schema.champs.every((champ) => champ.nom in derniere);
  const valeurs = Object.fromEntries(
    schema.champs.map((champ) => [
      champ.nom,
      formaterValeur(reprise ? derniere[champ.nom] : champ.valeur_par_defaut).replace(/ |\s/g, ""),
    ]),
  );
  return { schema, valeurs, reprise };
}

export function FormulairePredictionPage() {
  const etat = useDonnees(chargerFormulaire);
  return (
    <Etat etat={etat} titreErreur="Impossible de charger le formulaire" forme="formulaire">
      {(donnees) => <Formulaire {...donnees} />}
    </Etat>
  );
}

function Progression({ etapes, courante, onAller }) {
  const total = etapes.length + 1;
  const noms = [...etapes.map((etape) => etape.titre), "Vérifier"];
  return (
    <ol className="etapes" style={{ "--avance": courante / (total - 1) }}>
      {noms.map((nom, index) => {
        const etat = index < courante ? "faite" : index === courante ? "courante" : "a-venir";
        return (
          <li key={nom} className={`etape ${etat}`}>
            <button
              type="button"
              className="etape-bouton"
              disabled={index >= courante}
              aria-current={index === courante ? "step" : undefined}
              onClick={() => onAller(index)}
            >
              <span className="etape-numero" aria-hidden="true">
                {etat === "faite" ? (
                  <svg viewBox="0 0 24 24">
                    <path d="M6.5 12.5l3.5 3.5 7.5-8" />
                  </svg>
                ) : (
                  index + 1
                )}
              </span>
              <span className="etape-nom">
                <span className="sr">Étape {index + 1} sur {total} : </span>
                {nom}
                {etat === "faite" && <span className="sr"> (terminée, revenir à cette étape)</span>}
              </span>
            </button>
          </li>
        );
      })}
    </ol>
  );
}

function Formulaire({ schema, valeurs: initiales, reprise }) {
  const { aller } = useNavigation();
  const notifier = useNotifier();
  const etapes = useMemo(() => decouperEnEtapes(schema.champs), [schema]);
  const [courante, setCourante] = useState(0);
  const [valeurs, setValeurs] = useState(initiales);
  const [erreurs, setErreurs] = useState({});
  const [erreur, setErreur] = useState(null);
  const [enCours, setEnCours] = useState(false);
  const formulaire = useRef(null);
  const titre = useRef(null);
  const premierRendu = useRef(true);
  const recap = courante === etapes.length;

  useEffect(() => {
    if (premierRendu.current) {
      premierRendu.current = false;
      return;
    }
    titre.current?.focus();
  }, [courante]);

  function changer(nom, valeur) {
    setValeurs((courant) => ({ ...courant, [nom]: valeur }));
    setErreurs((courant) => ({ ...courant, [nom]: undefined }));
  }

  function erreursDe(champs) {
    return Object.fromEntries(
      champs.map((champ) => [champ.nom, erreurChamp(champ, valeurs[champ.nom])]).filter(([, texte]) => texte),
    );
  }

  function focaliserPremiereErreur(liste) {
    const premier = schema.champs.find((champ) => liste[champ.nom]);
    if (premier) {
      formulaire.current?.querySelector(`#${premier.nom}`)?.focus();
    }
  }

  function montrerErreurs(liste) {
    setErreurs(liste);
    const index = etapes.findIndex((etape) => etape.champs.some((champ) => liste[champ.nom]));
    if (index >= 0 && index !== courante) {
      setCourante(index);
      requestAnimationFrame(() => focaliserPremiereErreur(liste));
    } else {
      focaliserPremiereErreur(liste);
    }
  }

  function continuer() {
    const trouvees = erreursDe(etapes[courante].champs);
    if (Object.keys(trouvees).length > 0) {
      setErreurs((courant) => ({ ...courant, ...trouvees }));
      focaliserPremiereErreur(trouvees);
      return;
    }
    setCourante(courante + 1);
  }

  async function soumettre(event) {
    event.preventDefault();
    if (!recap) {
      continuer();
      return;
    }
    setErreur(null);
    const trouvees = erreursDe(schema.champs);
    if (Object.keys(trouvees).length > 0) {
      montrerErreurs(trouvees);
      return;
    }
    setEnCours(true);
    const saisie = Object.fromEntries(schema.champs.map((champ) => [champ.nom, nombreSaisi(valeurs[champ.nom])]));
    try {
      const creee = await api.creerPrediction(saisie);
      notifier("Prédiction enregistrée.");
      aller(`/predictions/${creee.id}`);
    } catch (error) {
      if (error.champs && Object.keys(error.champs).length > 0) {
        montrerErreurs(
          Object.fromEntries(Object.keys(error.champs).map((nom) => [nom, "Valeur refusée : vérifiez ce champ."])),
        );
      } else {
        setErreur(error);
      }
      setEnCours(false);
    }
  }

  const etape = etapes[courante];
  const nombreErreurs = recap ? 0 : etape.champs.filter((champ) => erreurs[champ.nom]).length;

  return (
    <section className="panel formulaire-etapes" aria-labelledby="titre-etape">
      <Progression etapes={etapes} courante={courante} onAller={setCourante} />
      <form ref={formulaire} onSubmit={soumettre} className="formulaire" noValidate>
        <div key={courante} className="etape-contenu">
          <header className="etape-tete">
            <p className="carte-meta">
              Étape {courante + 1} sur {etapes.length + 1}
            </p>
            <h2 id="titre-etape" ref={titre} tabIndex={-1}>
              {recap ? "Vérifiez vos réponses" : etape.titre}
            </h2>
            <p className="meta">
              {recap
                ? "Rien n'est enregistré avant « Calculer mon score ». Vous pouvez encore modifier chaque partie."
                : etape.detail}
              {!recap && courante === 0 && reprise && " Vos dernières réponses sont reprises : mettez à jour ce qui a changé."}
            </p>
          </header>
          {nombreErreurs > 0 && (
            <p className="erreur-champ" role="alert">
              {nombreErreurs === 1 ? "Un champ est à corriger." : `${nombreErreurs} champs sont à corriger.`}
            </p>
          )}
          {recap ? (
            <Recapitulatif etapes={etapes} valeurs={valeurs} onModifier={setCourante} />
          ) : (
            <div className="grille-champs">
              {etape.champs.map((champ) => (
                <Champ
                  key={champ.nom}
                  champ={champ}
                  valeur={valeurs[champ.nom]}
                  erreur={erreurs[champ.nom]}
                  onChange={(valeur) => changer(champ.nom, valeur)}
                />
              ))}
            </div>
          )}
        </div>
        <MessageErreur erreur={erreur} />
        <div className="actions etape-actions">
          {courante > 0 && (
            <button type="button" className="secondaire" onClick={() => setCourante(courante - 1)} disabled={enCours}>
              Retour
            </button>
          )}
          <span className="spacer" />
          {recap ? (
            <button type="submit" disabled={enCours} aria-busy={enCours || undefined}>
              {enCours ? "Calcul en cours…" : "Calculer mon score"}
            </button>
          ) : (
            <button type="submit">Continuer</button>
          )}
        </div>
      </form>
      {recap && <NoteEstimation />}
    </section>
  );
}

function Recapitulatif({ etapes, valeurs, onModifier }) {
  return (
    <div className="recap">
      {etapes.map((etape, index) => (
        <section key={etape.titre} className="recap-groupe" aria-labelledby={`recap-${index}`}>
          <div className="recap-tete">
            <h3 id={`recap-${index}`}>{etape.titre}</h3>
            <button type="button" className="secondaire petit" onClick={() => onModifier(index)}>
              Modifier<span className="sr"> : {etape.titre}</span>
            </button>
          </div>
          <dl>
            {etape.champs.map((champ) => (
              <div key={champ.nom}>
                <dt>
                  {champ.libelle} <Usage champ={champ} />
                </dt>
                <dd className="nombre">
                  {formaterValeur(nombreSaisi(valeurs[champ.nom]))} {uniteLisible(champ.unite)}
                </dd>
              </div>
            ))}
          </dl>
        </section>
      ))}
    </div>
  );
}

// --- Résultat ---------------------------------------------------------------------------------

/** Prédiction enregistrée juste avant `id` (parcourt l'historique, du plus récent au plus ancien). */
async function chargerPrecedente(id) {
  const TAILLE = 100;
  let page = 1;
  let reprendreAuDebut = false;
  for (;;) {
    const donnees = await api.historique(page, TAILLE);
    if (reprendreAuDebut) {
      return donnees.elements[0] ?? null;
    }
    const trouvee = precedenteDans(donnees.elements, id);
    if (trouvee) {
      return trouvee;
    }
    if (page >= donnees.pages) {
      return null;
    }
    // Dernière de sa page : la précédente ouvre la page suivante.
    reprendreAuDebut = trouvee === null;
    page += 1;
  }
}

async function chargerResultat(id) {
  const [prediction, schema, precedente] = await Promise.all([
    api.prediction(id),
    api.schemaPrediction(),
    chargerPrecedente(id),
  ]);
  return { prediction, schema, precedente };
}

export function PredictionPage({ id }) {
  const etat = useDonnees(() => chargerResultat(id), [id]);
  if (etat.chargement) {
    return <Chargement forme="resultat" />;
  }
  if (etat.erreur?.status === 404) {
    return (
      <Vide titre="Prédiction introuvable" action={{ vers: "/historique", libelle: "Voir mon historique" }}>
        Elle a peut-être été supprimée.
      </Vide>
    );
  }
  return (
    <Etat etat={etat} titreErreur="Impossible d'afficher ce résultat">
      {(donnees) => <Resultat key={id} {...donnees} />}
    </Etat>
  );
}

function Resultat({ prediction, schema, precedente }) {
  const { aller } = useNavigation();
  const notifier = useNotifier();
  const confirmer = useConfirmer();
  const [erreur, setErreur] = useState(null);
  const [scoreArrive, setScoreArrive] = useState(false);
  const compatible = saisieCompatible(prediction.saisie, schema.champs);
  const retardBarres = mouvementReduit() ? 0 : DUREE_SCORE_MS + 200;

  async function supprimer() {
    const ok = await confirmer({
      titre: "Supprimer cette prédiction ?",
      message: `Le résultat du ${formaterDate(prediction.cree_le)} disparaîtra de votre historique. Cette action est définitive.`,
      bouton: "Supprimer",
      danger: true,
    });
    if (!ok) {
      return;
    }
    try {
      await api.supprimerPrediction(prediction.id);
      notifier("Prédiction supprimée.");
      aller("/historique");
    } catch (error) {
      setErreur(error);
    }
  }

  return (
    <div className="pile">
      <div className="resultat-haut">
        <section className="carte resultat-score" aria-labelledby="titre-score">
          <header className="carte-tete">
            <h2 id="titre-score">Votre score estimé</h2>
            <p className="meta">Calculé le {formaterDate(prediction.cree_le)}</p>
          </header>
          <Jauge valeur={prediction.score} onFin={() => setScoreArrive(true)} />
          <p className={`resultat-niveau${scoreArrive ? " visible" : ""}`}>
            <span className="meta">Niveau</span> <Niveau niveau={prediction.niveau} />
          </p>
          <NoteEstimation />
          {prediction.score_borne && <Avertissement>{prediction.explication?.bornage?.message}</Avertissement>}
          {!compatible && (
            <Avertissement>
              Cette prédiction a été faite avec une version précédente du formulaire. Elle reste consultable, mais la
              simulation n&apos;est pas disponible.
            </Avertissement>
          )}
          <div className="actions">
            <Lien vers="/predire" className="bouton">
              Nouvelle prédiction
            </Lien>
            <button type="button" className="secondaire bouton-danger-doux" onClick={supprimer}>
              Supprimer
            </button>
          </div>
          <MessageErreur erreur={erreur} />
        </section>

        <section className="carte resultat-facteurs" aria-labelledby="titre-facteurs">
          <header className="carte-tete">
            <h2 id="titre-facteurs">Ce qui pèse sur votre score</h2>
            <p className="meta">En points, par rapport à un étudiant moyen de l&apos;enquête.</p>
          </header>
          <BarresContribution contributions={prediction.explication?.contributions} retard={retardBarres} />
          <Avertissement>{prediction.explication?.avertissement}</Avertissement>
        </section>
      </div>

      <Comparaison prediction={prediction} precedente={precedente} champs={schema.champs} />

      <section className="panel" aria-labelledby="titre-conseils">
        <h2 id="titre-conseils">Vos conseils</h2>
        <Recommandations bloc={prediction.recommandations} />
      </section>

      {compatible && <Simulation prediction={prediction} schema={schema} />}
    </div>
  );
}

function Comparaison({ prediction, precedente, champs }) {
  if (!precedente) {
    return (
      <section className="panel" aria-labelledby="titre-comparaison">
        <h2 id="titre-comparaison">Par rapport à la prédiction précédente</h2>
        <p className="meta">C&apos;est votre première prédiction : rien à comparer pour l&apos;instant.</p>
      </section>
    );
  }
  const modifiees = valeursModifiees(precedente.saisie, prediction.saisie, champs);
  const ecart = Math.round((prediction.score - precedente.score) * 100) / 100;
  return (
    <section className="panel" aria-labelledby="titre-comparaison">
      <h2 id="titre-comparaison">Par rapport à la prédiction précédente</h2>
      <div className="comparaison">
        <div className="comparaison-bloc">
          <span className="meta">Précédente ({formaterDate(precedente.cree_le)})</span>
          <strong className="nombre">{formaterNombre(precedente.score, 1)}</strong>
        </div>
        <svg className="comparaison-fleche" viewBox="0 0 24 24" aria-hidden="true">
          <path d="M5 12h13M13 7l5 5-5 5" />
        </svg>
        <div className="comparaison-bloc">
          <span className="meta">Celle-ci</span>
          <strong className="nombre">{formaterNombre(prediction.score, 1)}</strong>
        </div>
        <div className="comparaison-bloc">
          <span className="meta">Écart</span>
          <span className="comparaison-ecart">
            <Ecart valeur={ecart} />
          </span>
        </div>
      </div>
      {precedente.version_modele !== prediction.version_modele && (
        <Avertissement>
          La prédiction précédente a été calculée avec une version antérieure du modèle : l&apos;écart est seulement
          indicatif.
        </Avertissement>
      )}
      {modifiees.length === 0 ? (
        <p className="meta">Aucune réponse n&apos;a changé.</p>
      ) : (
        <div className="tableau-defilant">
          <table className="tableau">
            <caption className="sr">Réponses modifiées depuis la prédiction précédente</caption>
            <thead>
              <tr>
                <th scope="col">Réponse modifiée</th>
                <th scope="col" className="nombre">
                  Avant
                </th>
                <th scope="col" className="nombre">
                  Maintenant
                </th>
              </tr>
            </thead>
            <tbody>
              {modifiees.map((ligne) => (
                <tr key={ligne.nom}>
                  <th scope="row">{ligne.libelle}</th>
                  <td className="nombre">
                    {formaterValeur(ligne.avant)} {uniteLisible(ligne.unite)}
                  </td>
                  <td className="nombre">
                    {formaterValeur(ligne.apres)} {uniteLisible(ligne.unite)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function Simulation({ prediction, schema }) {
  const champs = useMemo(() => schema.champs.filter((champ) => champ.source === "modele"), [schema]);
  const [valeurs, setValeurs] = useState(() => ({ ...prediction.saisie }));
  const [resultat, setResultat] = useState(null);
  const [erreur, setErreur] = useState(null);
  const modifications = useMemo(() => {
    const liste = {};
    for (const champ of champs) {
      const valeur = Number(valeurs[champ.nom]);
      if (Number.isFinite(valeur) && valeur !== Number(prediction.saisie[champ.nom])) {
        liste[champ.nom] = valeur;
      }
    }
    return liste;
  }, [champs, valeurs, prediction]);
  const cle = JSON.stringify(modifications);
  const modifie = cle !== "{}";
  // Le résultat affiché correspond-il aux valeurs actuelles des curseurs ?
  const aJour = modifie && resultat?.cle === cle;

  useEffect(() => {
    if (!modifie) {
      return undefined;
    }
    let ignore = false;
    const minuteur = setTimeout(() => {
      api
        .simuler({ prediction_id: prediction.id, modifications: JSON.parse(cle) })
        .then((data) => {
          if (!ignore) {
            setResultat({ ...data, cle });
            setErreur(null);
          }
        })
        .catch((error) => {
          if (!ignore) {
            setErreur(error);
          }
        });
    }, 250);
    return () => {
      ignore = true;
      clearTimeout(minuteur);
    };
  }, [cle, modifie, prediction.id]);

  // Toujours une valeur reçue de l'API : le score enregistré, ou le dernier score simulé.
  const affiche = modifie && resultat ? resultat.score_simule : prediction.score;
  const ecart = modifie && resultat ? resultat.ecart : null;

  return (
    <section className="panel simulation" aria-labelledby="titre-simulation">
      <header className="carte-tete">
        <h2 id="titre-simulation">Et si…</h2>
        <p className="meta">
          Déplacez un curseur : le modèle recalcule le score avec cette valeur. Rien n&apos;est enregistré.
        </p>
      </header>
      <div className="simulation-corps">
        <div className="grille-curseurs">
          {champs.map((champ) => {
            const valeur = Number(valeurs[champ.nom]);
            const origine = Number(prediction.saisie[champ.nom]);
            const unite = uniteLisible(champ.unite);
            const texte = `${formaterValeur(valeur)} ${unite}`.trim();
            const change = valeur !== origine;
            return (
              <div key={champ.nom} className={`champ curseur${change ? " change" : ""}`}>
                <div className="champ-tete">
                  <label htmlFor={`simulation-${champ.nom}`}>{champ.libelle}</label>
                  <strong className="nombre">{texte}</strong>
                </div>
                <input
                  id={`simulation-${champ.nom}`}
                  type="range"
                  min={champ.minimum_observe}
                  max={champ.maximum_observe}
                  step={champ.pas === 0.01 ? 0.05 : champ.pas}
                  value={valeur}
                  aria-valuetext={texte}
                  style={{
                    "--rempli": `${((valeur - champ.minimum_observe) / (champ.maximum_observe - champ.minimum_observe)) * 100}%`,
                  }}
                  onChange={(event) =>
                    setValeurs((courant) => ({ ...courant, [champ.nom]: Number(event.target.value) }))
                  }
                />
                <small className="aide">
                  {change ? `Votre valeur : ${formaterValeur(origine)} ${unite}`.trim() : "Votre valeur actuelle"}
                </small>
              </div>
            );
          })}
        </div>
        <aside className="simulation-resultat" aria-live="polite" aria-busy={modifie && !aJour && !erreur}>
          <p className="carte-meta">{modifie ? "Score avec ces valeurs" : "Votre score actuel"}</p>
          <Jauge
            valeur={affiche}
            depart={prediction.score}
            duree={300}
            taille="moyenne"
            reference={modifie ? prediction.score : null}
            libelle={`${modifie ? "Score simulé" : "Score actuel"} : ${formaterNombre(affiche, 1)} sur 100`}
          />
          <p className="simulation-ecart">
            {ecart != null ? (
              <>
                <Ecart valeur={ecart} /> <span className="meta">par rapport à votre score</span>
              </>
            ) : (
              <span className="meta">Bougez un curseur pour comparer.</span>
            )}
          </p>
          {modifie && !aJour && !erreur && <p className="meta simulation-calcul">Calcul…</p>}
          {modifie && <MessageErreur erreur={erreur} />}
          {modifie && (
            <button type="button" className="secondaire petit" onClick={() => setValeurs({ ...prediction.saisie })}>
              Revenir à mes valeurs
            </button>
          )}
        </aside>
      </div>
      {modifie && resultat && (
        <div className="simulation-notes">
          {(resultat.avertissements ?? []).map((texte) => (
            <Avertissement key={texte}>{texte}</Avertissement>
          ))}
          <p className="mention">{resultat.mention}</p>
        </div>
      )}
    </section>
  );
}
