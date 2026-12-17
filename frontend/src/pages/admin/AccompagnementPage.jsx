import { useState } from "react";

import { Avertissement, Niveau } from "../../components/Avertissement";
import { Etat, Vide } from "../../components/Etats";
import { Lien } from "../../components/Lien";
import { Pagination } from "../../components/Pagination";
import { useDonnees } from "../../hooks/useDonnees";
import { formaterDate, formaterNombre } from "../../lib/nombres";
import * as api from "../../services/api";

/** Comptes dont la dernière prédiction est de niveau faible, avec ce qui fait baisser leur score. */
export function AccompagnementPage() {
  const [numero, setNumero] = useState(1);
  const etat = useDonnees(() => api.profilsFaibles(numero), [numero]);

  return (
    <Etat etat={etat} titreErreur="Impossible de charger les profils" forme="cartes">
      {(page) => (
        <div className="pile">
          <section className="panel">
            <p>
              Comptes dont la dernière estimation est sous {formaterNombre(page.seuil_faible, 0)} / 100. Pour chacun, les
              facteurs qui font le plus baisser son score.
            </p>
            <Avertissement>{page.avertissement}</Avertissement>
          </section>
          {page.total === 0 ? (
            <Vide titre="Aucun compte à accompagner">Aucune dernière prédiction n&apos;est de niveau faible.</Vide>
          ) : (
            <>
              <ul className="cartes">
                {page.elements.map((profil) => (
                  <li key={profil.utilisateur_id} className="carte">
                    <h2 className="titre-carte">
                      {profil.nom_complet} <Niveau niveau={profil.niveau} />
                    </h2>
                    <p className="meta">
                      {profil.utilisateur_email}
                      {profil.actif ? "" : " · compte désactivé"}
                    </p>
                    <p className="accompagnement-score">
                      <strong className="nombre">{formaterNombre(profil.score, 1)}</strong>
                      <span className="meta"> / 100, le {formaterDate(profil.cree_le)}</span>
                    </p>
                    {profil.facteurs_negatifs.length > 0 ? (
                      <ul className="liste-points">
                        {profil.facteurs_negatifs.map((facteur) => (
                          <li key={facteur.variable}>{facteur.explication}</li>
                        ))}
                      </ul>
                    ) : (
                      <p className="meta">Aucun facteur négatif enregistré.</p>
                    )}
                    <Lien vers={`/admin/predictions?utilisateur=${profil.utilisateur_id}`} className="bouton secondaire petit">
                      Voir ses prédictions
                    </Lien>
                  </li>
                ))}
              </ul>
              <Pagination page={page} onChanger={setNumero} />
            </>
          )}
        </div>
      )}
    </Etat>
  );
}
