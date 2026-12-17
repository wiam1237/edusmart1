import { useState } from "react";

import { useAuth } from "../auth";
import { MessageErreur } from "../components/Avertissement";
import { useConfirmer } from "../hooks/useConfirmer";
import { useNotifier } from "../hooks/useNotifier";
import { ROLE_ADMIN } from "../lib/routes";
import * as api from "../services/api";

const LONGUEUR_MINIMALE = 8;

export function ProfilPage() {
  const { utilisateur, setUtilisateur, deconnecter } = useAuth();
  const notifier = useNotifier();
  const confirmer = useConfirmer();
  const [nom, setNom] = useState(utilisateur.nom_complet);
  const [ancien, setAncien] = useState("");
  const [nouveau, setNouveau] = useState("");
  const [erreurNom, setErreurNom] = useState(null);
  const [erreurMotDePasse, setErreurMotDePasse] = useState(null);
  const [erreurSuppression, setErreurSuppression] = useState(null);
  const admin = utilisateur.role === ROLE_ADMIN;

  async function enregistrerNom(event) {
    event.preventDefault();
    setErreurNom(null);
    if (!nom.trim()) {
      setErreurNom({ message: "Entrez votre nom." });
      return;
    }
    try {
      setUtilisateur(await api.modifierNom(nom.trim()));
      notifier("Nom enregistré.");
    } catch (error) {
      setErreurNom(error);
    }
  }

  async function enregistrerMotDePasse(event) {
    event.preventDefault();
    setErreurMotDePasse(null);
    if (nouveau.length < LONGUEUR_MINIMALE) {
      setErreurMotDePasse({ message: `Le nouveau mot de passe doit contenir au moins ${LONGUEUR_MINIMALE} caractères.` });
      return;
    }
    try {
      await api.changerMotDePasse(ancien, nouveau);
      setAncien("");
      setNouveau("");
      notifier("Mot de passe modifié.");
    } catch (error) {
      setErreurMotDePasse(error);
    }
  }

  async function supprimer() {
    const ok = await confirmer({
      titre: "Supprimer votre compte ?",
      message: admin
        ? "Votre compte administrateur sera supprimé définitivement. Cette action est irréversible."
        : "Votre compte et toutes vos prédictions seront supprimés définitivement. Cette action est irréversible.",
      bouton: "Supprimer mon compte",
      danger: true,
    });
    if (!ok) {
      return;
    }
    setErreurSuppression(null);
    try {
      await api.supprimerCompte();
      notifier("Compte supprimé.");
      deconnecter();
    } catch (error) {
      setErreurSuppression(error);
    }
  }

  const initiales = utilisateur.nom_complet
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((mot) => mot[0]?.toUpperCase() || "")
    .join("");

  return (
    <div className="profil-page">
      <section className="carte profil-identite" aria-labelledby="titre-identite">
        <div className="entete-profil">
          <div className="avatar-grand" aria-hidden="true">
            {initiales}
          </div>
          <div>
            <h2 id="titre-identite">{utilisateur.nom_complet}</h2>
            <p className="email">{utilisateur.email}</p>
            <p className="meta">{admin ? "Administrateur" : "Étudiant"}</p>
          </div>
        </div>
        <form onSubmit={enregistrerNom} className="formulaire" noValidate>
          <div className="champ">
            <label htmlFor="nom">Nom complet</label>
            <input
              id="nom"
              value={nom}
              autoComplete="name"
              aria-invalid={erreurNom ? "true" : undefined}
              aria-describedby={erreurNom ? "nom-erreur" : undefined}
              onChange={(event) => setNom(event.target.value)}
            />
            {erreurNom && (
              <small id="nom-erreur" className="erreur-champ">
                {erreurNom.message}
              </small>
            )}
          </div>
          <button type="submit">Enregistrer le nom</button>
        </form>
      </section>
      <section className="carte" aria-labelledby="titre-mdp">
        <h2 id="titre-mdp">Mot de passe</h2>
        <p className="meta">Au moins {LONGUEUR_MINIMALE} caractères. Vous restez connecté.</p>
        <form onSubmit={enregistrerMotDePasse} className="formulaire" noValidate>
          <div className="champ">
            <label htmlFor="ancien">Mot de passe actuel</label>
            <input
              id="ancien"
              type="password"
              value={ancien}
              onChange={(event) => setAncien(event.target.value)}
              autoComplete="current-password"
              required
            />
          </div>
          <div className="champ">
            <label htmlFor="nouveau">Nouveau mot de passe</label>
            <input
              id="nouveau"
              type="password"
              value={nouveau}
              onChange={(event) => setNouveau(event.target.value)}
              autoComplete="new-password"
              aria-invalid={erreurMotDePasse ? "true" : undefined}
              aria-describedby={erreurMotDePasse ? "mdp-erreur" : undefined}
              required
            />
            {erreurMotDePasse && (
              <small id="mdp-erreur" className="erreur-champ">
                {erreurMotDePasse.message}
              </small>
            )}
          </div>
          <button type="submit">Changer le mot de passe</button>
        </form>
      </section>
      <section className="carte profil-zone" aria-labelledby="titre-suppression">
        <div>
          <h2 id="titre-suppression">Supprimer le compte</h2>
          <p>{admin ? "Votre compte sera supprimé." : "Votre compte et toutes vos prédictions seront supprimés."}</p>
          <MessageErreur erreur={erreurSuppression} />
        </div>
        <button type="button" className="danger" onClick={supprimer}>
          Supprimer le compte
        </button>
      </section>
    </div>
  );
}
