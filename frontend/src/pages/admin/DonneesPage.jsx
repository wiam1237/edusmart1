import { useRef, useState } from "react";

import { MessageErreur } from "../../components/Avertissement";
import { Etat, Vide } from "../../components/Etats";
import { useConfirmer } from "../../hooks/useConfirmer";
import { useNotifier } from "../../hooks/useNotifier";
import { Pagination } from "../../components/Pagination";
import { useDonnees } from "../../hooks/useDonnees";
import { formaterDate } from "../../lib/nombres";
import * as api from "../../services/api";

const STATUTS = { valide: "Validé", refuse: "Refusé" };

export function DonneesPage() {
  const notifier = useNotifier();
  const confirmer = useConfirmer();
  const [numero, setNumero] = useState(1);
  const etat = useDonnees(() => api.importsJeu(numero), [numero]);
  const [rapport, setRapport] = useState(null);
  const [erreur, setErreur] = useState(null);
  const [enCours, setEnCours] = useState(false);
  const champFichier = useRef(null);

  async function executer(travail) {
    setEnCours(true);
    setErreur(null);
    try {
      return await travail();
    } catch (error) {
      setErreur(error);
      return null;
    } finally {
      setEnCours(false);
      etat.recharger();
    }
  }

  async function envoyer(event) {
    event.preventDefault();
    const fichier = champFichier.current?.files?.[0];
    if (!fichier) {
      setErreur({ message: "Choisissez un fichier CSV." });
      return;
    }
    const resultat = await executer(() => api.envoyerJeu(fichier));
    if (resultat) {
      setRapport(resultat);
      notifier(resultat.statut === "valide" ? "Fichier validé et enregistré." : "Fichier refusé : voir le rapport.",
        resultat.statut === "valide" ? "succes" : "erreur");
      champFichier.current.value = "";
    }
  }

  async function recalculer(element) {
    const ok = await confirmer({
      titre: "Recalculer les indicateurs ?",
      message: `Les indicateurs de la page Enquête seront recalculés à partir de « ${element.nom_fichier} ». Le modèle ne change pas.`,
      bouton: "Recalculer",
    });
    if (!ok) {
      return;
    }
    const resultat = await executer(() => api.recalculerImport(element.id));
    if (resultat) {
      setRapport(resultat);
      notifier("Indicateurs recalculés.");
    }
  }

  async function revenir() {
    const ok = await confirmer({
      titre: "Revenir au fichier de référence ?",
      message: "Les indicateurs de la page Enquête seront de nouveau calculés sur le fichier de référence.",
      bouton: "Revenir à la référence",
    });
    if (!ok) {
      return;
    }
    if (await executer(() => api.revenirJeuReference())) {
      setRapport(null);
      notifier("Indicateurs du fichier de référence rétablis.");
    }
  }

  async function voirRapport(element) {
    const resultat = await executer(() => api.importJeu(element.id));
    if (resultat) {
      setRapport(resultat);
    }
  }

  return (
    <div className="pile">
      <section className="panel" aria-labelledby="titre-import">
        <h2 id="titre-import">Importer un fichier</h2>
        <p>
          Un fichier CSV aux mêmes colonnes que l&apos;enquête d&apos;origine. Une fois validé, il est stocké à part : le
          fichier d&apos;origine n&apos;est pas modifié et le modèle n&apos;est pas réentraîné. Le recalcul met à jour les
          indicateurs de la page Enquête.
        </p>
        <form onSubmit={envoyer} className="formulaire import">
          <div className="champ">
            <label htmlFor="fichier">Fichier CSV (UTF-8)</label>
            <input id="fichier" ref={champFichier} type="file" accept=".csv,text/csv" />
          </div>
          <div className="actions">
            <button type="submit" disabled={enCours}>
              {enCours ? "Traitement…" : "Importer et valider"}
            </button>
          </div>
        </form>
        <MessageErreur erreur={erreur} />
      </section>

      {rapport && <RapportImport resultat={rapport} onFermer={() => setRapport(null)} />}

      <section className="panel" aria-labelledby="titre-imports">
        <h2 id="titre-imports">Imports</h2>
        <Etat etat={etat} titreErreur="Impossible de charger les imports">
          {(page) => (
            <>
              <p className="actions">
                <span>
                  Indicateurs actuels :{" "}
                  {page.import_actif == null ? "fichier de référence" : `import n° ${page.import_actif}`}.
                </span>
                {page.import_actif != null && (
                  <button type="button" className="secondaire petit" disabled={enCours} onClick={revenir}>
                    Revenir au fichier de référence
                  </button>
                )}
              </p>
              {page.total === 0 ? (
                <Vide>Aucun fichier importé pour l&apos;instant.</Vide>
              ) : (
                <>
                  <div className="tableau-defilant">
                    <table className="tableau">
                      <caption className="sr">Historique des imports</caption>
                      <thead>
                        <tr>
                          <th scope="col">N°</th>
                          <th scope="col">Date</th>
                          <th scope="col">Fichier</th>
                          <th scope="col">Résultat</th>
                          <th scope="col">
                            <span className="sr">Actions</span>
                          </th>
                        </tr>
                      </thead>
                      <tbody>
                        {page.elements.map((element) => (
                          <tr key={element.id}>
                            <td>{element.id}</td>
                            <td>
                              {formaterDate(element.cree_le)}
                              <small className="sous-ligne">{element.administrateur_email}</small>
                            </td>
                            <td>
                              {element.nom_fichier}
                              {element.lignes != null && <small className="sous-ligne">{element.lignes} lignes</small>}
                            </td>
                            <td>
                              <span className={`pastille ${element.statut === "valide" ? "niveau-eleve" : "niveau-faible"}`}>
                                {STATUTS[element.statut] ?? element.statut}
                              </span>
                              {element.actif && <small className="sous-ligne">Indicateurs actuels</small>}
                            </td>
                            <td className="actions-ligne">
                              <button type="button" className="secondaire petit" disabled={enCours} onClick={() => voirRapport(element)}>
                                Voir le rapport
                              </button>
                              {element.statut === "valide" && (
                                <button type="button" className="secondaire petit" disabled={enCours} onClick={() => recalculer(element)}>
                                  Recalculer les indicateurs
                                </button>
                              )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  <Pagination page={page} onChanger={setNumero} />
                </>
              )}
            </>
          )}
        </Etat>
      </section>
    </div>
  );
}

function RapportImport({ resultat, onFermer }) {
  const rapport = resultat.rapport ?? {};
  const lignes = [
    ...(rapport.erreurs ?? []).map((ligne) => ({ ...ligne, gravite: "Erreur" })),
    ...(rapport.avertissements ?? []).map((ligne) => ({ ...ligne, gravite: "Avertissement" })),
  ];
  return (
    <section className="panel" aria-labelledby="titre-rapport">
      <div className="entete-carte">
        <h2 id="titre-rapport">
          Rapport de validation : {resultat.nom_fichier} (n° {resultat.id})
        </h2>
        <button type="button" className="secondaire petit" onClick={onFermer}>
          Fermer
        </button>
      </div>
      <p className={resultat.statut === "valide" ? "succes" : "health-error"}>{resultat.message}</p>
      {rapport.lignes != null && (
        <p className="meta">
          {rapport.lignes} lignes, {rapport.colonnes} colonnes.
        </p>
      )}
      {lignes.length === 0 ? (
        <p>Aucune erreur ni avertissement.</p>
      ) : (
        <div className="tableau-defilant">
          <table className="tableau">
            <caption className="sr">Erreurs et avertissements</caption>
            <thead>
              <tr>
                <th scope="col">Type</th>
                <th scope="col">Colonne</th>
                <th scope="col">Message</th>
                <th scope="col">Lignes concernées</th>
              </tr>
            </thead>
            <tbody>
              {lignes.map((ligne, index) => (
                <tr key={`${ligne.code}-${ligne.colonne}-${index}`}>
                  <td>{ligne.gravite}</td>
                  <td>{ligne.colonne ?? "—"}</td>
                  <td>{ligne.message}</td>
                  <td>
                    {ligne.nombre}
                    {(ligne.lignes_exemples ?? []).length > 0 && ` (ex. ${ligne.lignes_exemples.join(", ")})`}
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
