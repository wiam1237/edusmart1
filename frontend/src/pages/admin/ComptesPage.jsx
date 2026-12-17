import { useEffect, useState } from "react";

import { useAuth } from "../../auth";
import { MessageErreur } from "../../components/Avertissement";
import { Etat, Vide } from "../../components/Etats";
import { Lien } from "../../components/Lien";
import { Pagination } from "../../components/Pagination";
import { EnTeteTri, NoteLot } from "../../components/Tableau";
import { useConfirmer } from "../../hooks/useConfirmer";
import { useDonnees } from "../../hooks/useDonnees";
import { useNotifier } from "../../hooks/useNotifier";
import { TAILLE_LOT, useTableau } from "../../hooks/useTableau";
import { formaterDate } from "../../lib/nombres";
import { useNavigation } from "../../navigation";
import * as api from "../../services/api";

const ROLES = { etudiant: "Étudiant", administrateur: "Administrateur" };
const VALEURS_TRI = {
  nom: (compte) => compte.nom_complet,
  role: (compte) => ROLES[compte.role],
  etat: (compte) => (compte.actif ? 0 : 1),
  cree: (compte) => new Date(compte.cree_le).getTime(),
};

export function ComptesPage() {
  const { route } = useNavigation();
  const depart = route.params.get("recherche") ?? "";
  const [saisie, setSaisie] = useState(depart);
  const [filtres, setFiltres] = useState({ recherche: depart.trim(), role: "", actif: "" });
  const etat = useDonnees(() => api.comptesAdmin({ ...filtres, taille: TAILLE_LOT }), [filtres]);

  // La recherche part 300 ms après la dernière frappe.
  useEffect(() => {
    const minuteur = setTimeout(() => {
      setFiltres((courant) => (courant.recherche === saisie.trim() ? courant : { ...courant, recherche: saisie.trim() }));
    }, 300);
    return () => clearTimeout(minuteur);
  }, [saisie]);

  function filtrer(cle, valeur) {
    setFiltres((courant) => ({ ...courant, [cle]: valeur }));
  }

  const filtresActifs = Boolean(filtres.recherche || filtres.role || filtres.actif);

  return (
    <section className="panel">
      <form className="filtres" role="search" onSubmit={(event) => event.preventDefault()}>
        <div className="champ">
          <label htmlFor="recherche-compte">Rechercher</label>
          <input
            id="recherche-compte"
            type="search"
            placeholder="Nom ou email"
            value={saisie}
            onChange={(event) => setSaisie(event.target.value)}
          />
        </div>
        <div className="champ">
          <label htmlFor="filtre-role">Rôle</label>
          <select id="filtre-role" value={filtres.role} onChange={(event) => filtrer("role", event.target.value)}>
            <option value="">Tous</option>
            <option value="etudiant">Étudiants</option>
            <option value="administrateur">Administrateurs</option>
          </select>
        </div>
        <div className="champ">
          <label htmlFor="filtre-etat">État</label>
          <select id="filtre-etat" value={filtres.actif} onChange={(event) => filtrer("actif", event.target.value)}>
            <option value="">Tous</option>
            <option value="true">Actifs</option>
            <option value="false">Désactivés</option>
          </select>
        </div>
      </form>
      <p className="meta">Le dernier administrateur actif ne peut être ni désactivé, ni rétrogradé, ni supprimé.</p>
      <Etat etat={etat} titreErreur="Impossible de charger les comptes" forme="tableau">
        {(lot) =>
          lot.total === 0 ? (
            <Vide titre="Aucun compte trouvé">
              {filtresActifs ? "Modifiez la recherche ou les filtres." : "Aucun compte n'est encore enregistré."}
            </Vide>
          ) : (
            <TableauComptes lot={lot} recharger={etat.recharger} />
          )
        }
      </Etat>
    </section>
  );
}

function TableauComptes({ lot, recharger }) {
  const { utilisateur } = useAuth();
  const notifier = useNotifier();
  const confirmer = useConfirmer();
  const [erreur, setErreur] = useState(null);
  const [message, setMessage] = useState("");
  const { page, tri, trierPar, allerA } = useTableau(lot.elements, VALEURS_TRI, { cle: "nom", sens: "asc" });

  async function agir(question, travail, succes) {
    if (!(await confirmer(question))) {
      return;
    }
    setErreur(null);
    setMessage("");
    try {
      const resultat = await travail();
      notifier(succes);
      if (resultat?.message) {
        setMessage(resultat.message);
      }
      recharger();
    } catch (error) {
      setErreur(error);
      recharger();
    }
  }

  function changerRole(compte, role) {
    return agir(
      {
        titre: `Passer en ${ROLES[role].toLowerCase()} ?`,
        message: `${compte.nom_complet} (${compte.email}) aura les droits d'un ${ROLES[role].toLowerCase()}.`,
        bouton: "Changer le rôle",
      },
      () => api.modifierCompte(compte.id, { role }),
      `Rôle de ${compte.nom_complet} modifié.`,
    );
  }

  function basculer(compte) {
    return agir(
      {
        titre: compte.actif ? "Désactiver ce compte ?" : "Réactiver ce compte ?",
        message: compte.actif
          ? `${compte.nom_complet} (${compte.email}) ne pourra plus se connecter. Ses prédictions sont gardées.`
          : `${compte.nom_complet} (${compte.email}) pourra de nouveau se connecter.`,
        bouton: compte.actif ? "Désactiver" : "Réactiver",
        danger: compte.actif,
      },
      () => api.modifierCompte(compte.id, { actif: !compte.actif }),
      compte.actif ? "Compte désactivé." : "Compte réactivé.",
    );
  }

  function reinitialiser(compte) {
    return agir(
      {
        titre: "Réinitialiser le mot de passe ?",
        message: `L'ancien mot de passe de ${compte.nom_complet} ne fonctionnera plus et ses sessions seront fermées.`,
        bouton: "Réinitialiser",
        danger: true,
      },
      () => api.reinitialiserCompte(compte.id),
      "Mot de passe réinitialisé.",
    );
  }

  function supprimer(compte) {
    return agir(
      {
        titre: "Supprimer ce compte ?",
        message: `Le compte de ${compte.nom_complet} (${compte.email}) et toutes ses prédictions seront supprimés. Cette action est irréversible.`,
        bouton: "Supprimer définitivement",
        danger: true,
      },
      () => api.supprimerCompteAdmin(compte.id),
      "Compte supprimé.",
    );
  }

  return (
    <>
      <MessageErreur erreur={erreur} />
      {message && <p className="succes">{message}</p>}
      <p className="meta" aria-live="polite">
        {lot.total} compte{lot.total > 1 ? "s" : ""}
      </p>
      <NoteLot total={lot.total} charges={lot.elements.length} />
      <div className="tableau-defilant">
        <table className="tableau">
          <caption className="sr">Comptes, triables par colonne</caption>
          <thead>
            <tr>
              <EnTeteTri cle="nom" tri={tri} onTrier={trierPar}>
                Nom
              </EnTeteTri>
              <EnTeteTri cle="role" tri={tri} onTrier={trierPar}>
                Rôle
              </EnTeteTri>
              <EnTeteTri cle="etat" tri={tri} onTrier={trierPar}>
                État
              </EnTeteTri>
              <EnTeteTri cle="cree" tri={tri} onTrier={trierPar} sensParDefaut="desc" nombre>
                Créé le
              </EnTeteTri>
              <th scope="col">
                <span className="sr">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {page.elements.map((compte) => {
              const soiMeme = compte.id === utilisateur.id;
              return (
                <tr key={compte.id}>
                  <th scope="row">
                    {compte.nom_complet}
                    {soiMeme && " (vous)"}
                    <small className="sous-ligne">{compte.email}</small>
                  </th>
                  <td>
                    {soiMeme ? (
                      ROLES[compte.role]
                    ) : (
                      <select
                        className="select-compact"
                        value={compte.role}
                        aria-label={`Rôle de ${compte.nom_complet}`}
                        onChange={(event) => changerRole(compte, event.target.value)}
                      >
                        <option value="etudiant">Étudiant</option>
                        <option value="administrateur">Administrateur</option>
                      </select>
                    )}
                  </td>
                  <td>
                    <span className={`pastille ${compte.actif ? "niveau-eleve" : "niveau-faible"}`}>
                      {compte.actif ? "Actif" : "Désactivé"}
                    </span>
                  </td>
                  <td className="nombre">{formaterDate(compte.cree_le)}</td>
                  <td className="actions-ligne">
                    {soiMeme ? (
                      <Lien vers="/profil" className="bouton secondaire petit">
                        Mon profil
                      </Lien>
                    ) : (
                      <>
                        <button type="button" className="secondaire petit" onClick={() => basculer(compte)}>
                          {compte.actif ? "Désactiver" : "Réactiver"}
                        </button>
                        <button type="button" className="secondaire petit" onClick={() => reinitialiser(compte)}>
                          Réinitialiser le mot de passe
                        </button>
                        <button type="button" className="secondaire petit bouton-danger-doux" onClick={() => supprimer(compte)}>
                          Supprimer
                        </button>
                      </>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <Pagination page={page} onChanger={allerA} />
    </>
  );
}
