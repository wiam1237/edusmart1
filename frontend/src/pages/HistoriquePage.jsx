import { useState } from "react";

import { MessageErreur, Niveau } from "../components/Avertissement";
import { Etat, Vide } from "../components/Etats";
import { Lien } from "../components/Lien";
import { Pagination } from "../components/Pagination";
import { EnTeteTri, NoteLot } from "../components/Tableau";
import { useConfirmer } from "../hooks/useConfirmer";
import { useDonnees } from "../hooks/useDonnees";
import { useNotifier } from "../hooks/useNotifier";
import { TAILLE_LOT, useTableau } from "../hooks/useTableau";
import { formaterDate, formaterNombre } from "../lib/nombres";
import * as api from "../services/api";

const VALEURS_TRI = {
  date: (element) => new Date(element.cree_le).getTime(),
  score: (element) => element.score,
};

export function HistoriquePage() {
  const etat = useDonnees(() => api.historique(1, TAILLE_LOT));
  return (
    <section className="panel">
      <Etat etat={etat} titreErreur="Impossible de charger l'historique" forme="tableau">
        {(lot) =>
          lot.total === 0 ? (
            <Vide titre="Aucune prédiction pour le moment" action={{ vers: "/predire", libelle: "Faire une prédiction" }}>
              Vos prédictions apparaîtront ici, de la plus récente à la plus ancienne.
            </Vide>
          ) : (
            <TableauHistorique lot={lot} recharger={etat.recharger} />
          )
        }
      </Etat>
    </section>
  );
}

function TableauHistorique({ lot, recharger }) {
  const notifier = useNotifier();
  const confirmer = useConfirmer();
  const [erreur, setErreur] = useState(null);
  const { page, tri, trierPar, allerA } = useTableau(lot.elements, VALEURS_TRI, { cle: "date", sens: "desc" });

  async function supprimer(element) {
    const ok = await confirmer({
      titre: "Supprimer cette prédiction ?",
      message: `La prédiction du ${formaterDate(element.cree_le)} (${formaterNombre(element.score, 1)} / 100) disparaîtra de votre historique. Cette action est définitive.`,
      bouton: "Supprimer",
      danger: true,
    });
    if (!ok) {
      return;
    }
    setErreur(null);
    try {
      await api.supprimerPrediction(element.id);
      notifier("Prédiction supprimée.");
      recharger();
    } catch (error) {
      setErreur(error);
    }
  }

  return (
    <>
      <p className="meta">
        {lot.total} prédiction{lot.total > 1 ? "s" : ""}. Scores sur 100. Cliquez un titre de colonne pour trier.
      </p>
      <NoteLot total={lot.total} charges={lot.elements.length} recherche={false} />
      <MessageErreur erreur={erreur} />
      <div className="tableau-defilant">
        <table className="tableau">
          <caption className="sr">Vos prédictions, triables par colonne</caption>
          <thead>
            <tr>
              <EnTeteTri cle="date" tri={tri} onTrier={trierPar} sensParDefaut="desc">
                Date
              </EnTeteTri>
              <EnTeteTri cle="score" tri={tri} onTrier={trierPar} sensParDefaut="desc" nombre>
                Score
              </EnTeteTri>
              <th scope="col">Niveau</th>
              <th scope="col">
                <span className="sr">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {page.elements.map((element) => (
              <tr key={element.id}>
                <td>{formaterDate(element.cree_le)}</td>
                <td className="nombre">
                  {formaterNombre(element.score, 1)} <small className="unite-tableau">/ 100</small>
                </td>
                <td>
                  <Niveau niveau={element.niveau} />
                </td>
                <td className="actions-ligne">
                  <Lien vers={`/predictions/${element.id}`} className="bouton secondaire petit">
                    Voir le détail
                  </Lien>
                  <button type="button" className="secondaire petit bouton-danger-doux" onClick={() => supprimer(element)}>
                    Supprimer
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Pagination page={page} onChanger={allerA} />
    </>
  );
}
