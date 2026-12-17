import { useMemo, useState } from "react";

import { Niveau } from "../../components/Avertissement";
import { Etat, Vide } from "../../components/Etats";
import { Lien } from "../../components/Lien";
import { Pagination } from "../../components/Pagination";
import { EnTeteTri, NoteLot } from "../../components/Tableau";
import { useDonnees } from "../../hooks/useDonnees";
import { TAILLE_LOT, useTableau } from "../../hooks/useTableau";
import { formaterDate, formaterNombre } from "../../lib/nombres";
import { normaliser } from "../../lib/palette";
import { useNavigation } from "../../navigation";
import * as api from "../../services/api";

const VALEURS_TRI = {
  date: (element) => new Date(element.cree_le).getTime(),
  compte: (element) => element.utilisateur_email,
  score: (element) => element.score,
};

/** Toutes les prédictions, éventuellement filtrées sur un compte (?utilisateur=ID). */
export function PredictionsAdminPage() {
  const { route } = useNavigation();
  const utilisateurId = route.params.get("utilisateur") ?? "";
  const etat = useDonnees(() => api.predictionsAdmin({ taille: TAILLE_LOT, utilisateurId }), [utilisateurId]);

  return (
    <section className="panel">
      {utilisateurId && (
        <p className="filtre-actif">
          Prédictions d&apos;un seul compte
          {etat.donnees?.elements[0] ? ` : ${etat.donnees.elements[0].utilisateur_email}` : ""}.{" "}
          <Lien vers="/admin/predictions">Voir toutes les prédictions</Lien>
        </p>
      )}
      <Etat etat={etat} titreErreur="Impossible de charger les prédictions" forme="tableau">
        {(lot) =>
          lot.total === 0 ? (
            <Vide titre="Aucune prédiction">
              {utilisateurId ? "Ce compte n'a pas encore fait de prédiction." : "Aucune prédiction n'a encore été enregistrée."}
            </Vide>
          ) : (
            <TableauPredictions lot={lot} unCompte={Boolean(utilisateurId)} />
          )
        }
      </Etat>
    </section>
  );
}

function TableauPredictions({ lot, unCompte }) {
  const [recherche, setRecherche] = useState("");
  const visibles = useMemo(() => {
    const cherche = normaliser(recherche);
    return cherche ? lot.elements.filter((element) => normaliser(element.utilisateur_email).includes(cherche)) : lot.elements;
  }, [lot, recherche]);
  const { page, tri, trierPar, allerA } = useTableau(visibles, VALEURS_TRI, { cle: "date", sens: "desc" });

  return (
    <>
      {!unCompte && (
        <div className="filtres filtres-simple">
          <div className="champ">
            <label htmlFor="recherche-prediction">Rechercher un compte</label>
            <input
              id="recherche-prediction"
              type="search"
              placeholder="Email"
              value={recherche}
              onChange={(event) => {
                setRecherche(event.target.value);
                allerA(1);
              }}
            />
          </div>
        </div>
      )}
      <p className="meta" aria-live="polite">
        {recherche ? `${visibles.length} sur ${lot.total}` : lot.total} prédiction{lot.total > 1 ? "s" : ""}. Le détail
        d&apos;une prédiction reste visible par son seul propriétaire.
      </p>
      <NoteLot total={lot.total} charges={lot.elements.length} />
      {visibles.length === 0 ? (
        <Vide titre="Aucune prédiction pour cette recherche">Essayez une autre partie de l&apos;email.</Vide>
      ) : (
        <>
          <div className="tableau-defilant">
            <table className="tableau">
              <caption className="sr">Prédictions, triables par colonne</caption>
              <thead>
                <tr>
                  <EnTeteTri cle="date" tri={tri} onTrier={trierPar} sensParDefaut="desc">
                    Date
                  </EnTeteTri>
                  <EnTeteTri cle="compte" tri={tri} onTrier={trierPar}>
                    Compte
                  </EnTeteTri>
                  <EnTeteTri cle="score" tri={tri} onTrier={trierPar} sensParDefaut="desc" nombre>
                    Score
                  </EnTeteTri>
                  <th scope="col">Niveau</th>
                </tr>
              </thead>
              <tbody>
                {page.elements.map((element) => (
                  <tr key={element.id}>
                    <td>{formaterDate(element.cree_le)}</td>
                    <td>
                      {unCompte ? (
                        element.utilisateur_email
                      ) : (
                        <Lien vers={`/admin/predictions?utilisateur=${element.utilisateur_id}`} className="lien-texte">
                          {element.utilisateur_email}
                        </Lien>
                      )}
                    </td>
                    <td className="nombre">
                      {formaterNombre(element.score, 1)} <small className="unite-tableau">/ 100</small>
                    </td>
                    <td>
                      <Niveau niveau={element.niveau} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={page} onChanger={allerA} />
        </>
      )}
    </>
  );
}
