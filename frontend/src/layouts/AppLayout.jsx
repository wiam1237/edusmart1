import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";

import { useAuth } from "../auth";
import { Chargement } from "../components/Etats";
import { Icone } from "../components/Icone";
import { Lien } from "../components/Lien";
import { Palette } from "../components/Palette";
import { useNotifier } from "../hooks/useNotifier";
import { ecrireBarre, estRaccourciBarre, lireBarre } from "../lib/barre";
import { estRaccourciPalette } from "../lib/palette";
import { ACCUEIL, MENUS, ROLE_ADMIN, estActif, titreDe } from "../lib/routes";
import { useNavigation } from "../navigation";
import * as api from "../services/api";

const MOBILE = "(max-width: 760px)";

function initiales(nom) {
  const morceaux = (nom || "?").trim().split(/\s+/).slice(0, 2);
  return morceaux.map((mot) => mot[0]?.toUpperCase() || "").join("");
}

function Marque({ vers = "/" }) {
  return (
    <Lien vers={vers} className="porte-marque">
      <svg viewBox="0 0 32 32" aria-hidden="true">
        <circle cx="16" cy="16" r="3.2" />
        <path d="M16 3.5v4.2M16 24.3v4.2M3.5 16h4.2M24.3 16h4.2M6.4 6.4l3 3M22.6 22.6l3 3M25.6 6.4l-3 3M9.4 22.6l-3 3" />
      </svg>
      <strong>EduSmart</strong>
    </Lien>
  );
}

/** Chemin vert de la page de connexion : il se dessine une fois, à l'ouverture. */
function VisuelChemin() {
  const trace =
    "M40 860 C 30 680, 280 700, 270 540 C 260 390, 40 420, 110 270 C 160 160, 360 140, 430 250 C 510 380, 400 470, 330 520 C 240 590, 200 720, 280 880";
  return (
    <svg className="porte-chemin" viewBox="0 0 560 800" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      <defs>
        <filter id="porte-ombre" x="-50%" y="-50%" width="200%" height="200%">
          <feDropShadow dx="0" dy="10" stdDeviation="8" floodColor="#7f9a82" floodOpacity="0.4" />
        </filter>
      </defs>
      <path className="chemin-trace" pathLength="1" d={trace} fill="none" stroke="#b7c9b5" strokeWidth="118" strokeLinecap="round" />
      <path className="chemin-trace" pathLength="1" d={trace} fill="none" stroke="#d4e3d2" strokeWidth="86" strokeLinecap="round" />
      <path className="chemin-trace" pathLength="1" d={trace} fill="none" stroke="#e8f1e7" strokeWidth="52" strokeLinecap="round" />
      <path
        className="chemin-pointilles"
        d={trace}
        fill="none"
        stroke="#a9bda8"
        strokeWidth="2.5"
        strokeLinecap="butt"
        strokeDasharray="1 54"
      />
      <circle className="chemin-repere" cx="372" cy="255" r="26" fill="#f7faf7" filter="url(#porte-ombre)" />
    </svg>
  );
}

/** Champ « Poser une question » de l'étudiant : ouvre l'assistant avec la question. */
function PoserQuestion() {
  const { aller } = useNavigation();
  const [question, setQuestion] = useState("");

  function envoyer(event) {
    event.preventDefault();
    const texte = question.trim();
    setQuestion("");
    aller(texte ? `/assistant?q=${encodeURIComponent(texte)}` : "/assistant");
  }

  return (
    <form className="recherche" role="search" onSubmit={envoyer}>
      <label htmlFor="poser-question" className="sr">
        Poser une question à l&apos;assistant
      </label>
      <input
        id="poser-question"
        type="text"
        value={question}
        placeholder="Poser une question…"
        onChange={(event) => setQuestion(event.target.value)}
      />
      <button type="submit" aria-label="Envoyer la question à l'assistant">
        <Icone nom="fleche" />
      </button>
    </form>
  );
}

function useEcranMobile() {
  const [mobile, setMobile] = useState(() => window.matchMedia?.(MOBILE).matches ?? false);
  useEffect(() => {
    const requete = window.matchMedia?.(MOBILE);
    if (!requete) {
      return undefined;
    }
    const suivre = () => setMobile(requete.matches);
    requete.addEventListener("change", suivre);
    return () => requete.removeEventListener("change", suivre);
  }, []);
  return mobile;
}

/** Fond noir sous le lien actif : il glisse d'une page à l'autre. Position mesurée dans la liste. */
function useIndicateur(liste, cle) {
  const [position, setPosition] = useState(null);
  const mesurer = useCallback(() => {
    const actif = liste.current?.querySelector('[aria-current="page"]');
    setPosition(actif ? { y: actif.offsetTop, hauteur: actif.offsetHeight } : null);
  }, [liste]);

  useLayoutEffect(() => {
    const image = requestAnimationFrame(mesurer);
    return () => cancelAnimationFrame(image);
  }, [mesurer, cle]);

  useEffect(() => {
    if (!liste.current || typeof ResizeObserver === "undefined") {
      return undefined;
    }
    const observateur = new ResizeObserver(mesurer);
    observateur.observe(liste.current);
    return () => observateur.disconnect();
  }, [liste, mesurer]);

  return position;
}

function Rail({ role, utilisateur, replie, mobile, ouvert, onBasculer, onFermer, deconnecter }) {
  const { route } = useNavigation();
  const liste = useRef(null);
  const [bulle, setBulle] = useState(null);
  const [glisse, setGlisse] = useState(false);
  const admin = role === ROLE_ADMIN;
  const menu = MENUS[role] ?? [];
  const position = useIndicateur(liste, `${route.page}|${replie}|${mobile}|${ouvert}`);
  const avecBulles = replie && !mobile;
  const rail = useRef(null);

  // Un focus dans la barre étroite peut la faire défiler de côté : on la remet en place.
  useEffect(() => {
    if (rail.current) {
      rail.current.scrollLeft = 0;
    }
  }, [replie]);

  // Pas de glissement au premier placement, seulement d'une page à l'autre.
  useEffect(() => {
    if (position && !glisse) {
      const image = requestAnimationFrame(() => setGlisse(true));
      return () => cancelAnimationFrame(image);
    }
    return undefined;
  }, [position, glisse]);

  function montrerBulle(event) {
    const cible = event.target.closest?.("[data-bulle]");
    if (!avecBulles || !cible) {
      setBulle(null);
      return;
    }
    const cadre = cible.getBoundingClientRect();
    setBulle({ texte: cible.dataset.bulle, x: cadre.right + 10, y: cadre.top + cadre.height / 2 });
  }

  return (
    <>
      <nav
        ref={rail}
        onScroll={(event) => {
          if (event.currentTarget.scrollLeft) {
            event.currentTarget.scrollLeft = 0;
          }
        }}
        id="menu-principal"
        className={`rail${replie && !mobile ? " replie" : ""}${mobile ? " tiroir" : ""}${ouvert ? " ouvert" : ""}`}
        aria-label="Menu principal"
        onPointerOver={montrerBulle}
        onPointerLeave={() => setBulle(null)}
        onFocus={montrerBulle}
        onBlur={() => setBulle(null)}
      >
        <div className="rail-tete">
          <Lien vers={ACCUEIL[role] ?? "/"} className="rail-marque">
            <svg viewBox="0 0 48 48" aria-hidden="true">
              <circle cx="24" cy="24" r="5" />
              <path d="M24 6v6M24 36v6M6 24h6M36 24h6M11 11l4 4M33 33l4 4M37 11l-4 4M15 33l-4 4" />
            </svg>
            <span className="rail-texte">
              <strong>EduSmart</strong>
              <small>{admin ? "Administration" : "Espace étudiant"}</small>
            </span>
          </Lien>
          {mobile && (
            <button type="button" className="bouton-icone" onClick={onFermer} aria-label="Fermer le menu">
              <Icone nom="fermer" />
            </button>
          )}
        </div>
        <div className={`rail-menu${position ? " avec-indicateur" : ""}`}>
          {position && (
            <span
              className={`rail-indicateur${glisse ? " glisse" : ""}`}
              style={{ transform: `translateY(${position.y}px)`, height: position.hauteur }}
              aria-hidden="true"
            />
          )}
          <ul className="rail-liens" ref={liste}>
            {menu.map((lien) => (
              <li key={lien.vers}>
                <Lien vers={lien.vers} className="rail-lien" actif={estActif(lien, route)} bulle={lien.libelle}>
                  <Icone nom={lien.icone} />
                  <span className="rail-texte">{lien.libelle}</span>
                </Lien>
              </li>
            ))}
          </ul>
        </div>
        <span className="spacer" />
        {!mobile && (
          <button
            type="button"
            className="rail-lien rail-replier"
            onClick={onBasculer}
            aria-expanded={!replie}
            aria-controls="menu-principal"
            aria-keyshortcuts="Control+B"
            data-bulle="Déplier le menu (Ctrl + B)"
          >
            <Icone nom="panneau" />
            <span className="rail-texte">{replie ? "Déplier le menu" : "Replier le menu"}</span>
            <kbd className="rail-texte">Ctrl B</kbd>
          </button>
        )}
        <div className="rail-compte" data-bulle={`${utilisateur.nom_complet} · ${admin ? "Administrateur" : "Étudiant"}`}>
          <span className="avatar-mini" aria-hidden="true">
            {initiales(utilisateur.nom_complet)}
          </span>
          <span className="rail-nom rail-texte">
            <strong>{utilisateur.nom_complet}</strong>
            <small>{admin ? "Administrateur" : "Étudiant"}</small>
          </span>
        </div>
        <button type="button" className="rail-lien rail-sortie" onClick={deconnecter} data-bulle="Se déconnecter">
          <Icone nom="sortie" />
          <span className="rail-texte">Se déconnecter</span>
        </button>
      </nav>
      {bulle && avecBulles && (
        <span className="rail-bulle" role="presentation" style={{ left: bulle.x, top: bulle.y }}>
          {bulle.texte}
        </span>
      )}
    </>
  );
}

export function AppLayout({ children }) {
  const { utilisateur, pret, deconnecter } = useAuth();
  const { route, aller } = useNavigation();
  const notifier = useNotifier();
  const principal = useRef(null);
  const premierAffichage = useRef(true);
  const mobile = useEcranMobile();
  const [replie, setReplie] = useState(() => lireBarre(window.localStorage, window.innerWidth));
  // Adresse de la page où le panneau mobile a été ouvert : changer de page le referme.
  const [tiroir, setTiroir] = useState(null);
  const [palette, setPalette] = useState(false);
  const role = utilisateur?.role;
  const { titre, sousTitre } = titreDe(route, role);

  // Titre de l'onglet, et focus sur le contenu après un changement de page (lecteurs d'écran, clavier).
  useEffect(() => {
    document.title = utilisateur ? `${titre} · EduSmart` : "EduSmart";
    if (premierAffichage.current) {
      premierAffichage.current = false;
      return;
    }
    principal.current?.focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }, [route.chemin, titre, utilisateur]);

  const basculerBarre = useCallback(() => {
    if (window.matchMedia?.(MOBILE).matches) {
      const chemin = window.location.pathname.replace(/\/+$/, "") || "/";
      setTiroir((ouvert) => (ouvert === chemin ? null : chemin));
      return;
    }
    setReplie((courant) => {
      ecrireBarre(window.localStorage, !courant);
      return !courant;
    });
  }, []);

  useEffect(() => {
    if (!utilisateur) {
      return undefined;
    }
    const touche = (event) => {
      if (estRaccourciBarre(event)) {
        event.preventDefault();
        basculerBarre();
      } else if (estRaccourciPalette(event)) {
        event.preventDefault();
        setPalette((ouverte) => !ouverte);
      } else if (event.key === "Escape") {
        setTiroir(null);
      }
    };
    window.addEventListener("keydown", touche);
    return () => window.removeEventListener("keydown", touche);
  }, [utilisateur, basculerBarre]);

  const executer = useCallback(
    async (commande) => {
      if (commande.vers) {
        aller(commande.vers);
      } else if (commande.action === "basculer-barre") {
        basculerBarre();
      } else if (commande.action === "deconnecter") {
        deconnecter();
      } else if (commande.action === "dernier-resultat") {
        try {
          const page = await api.historique(1, 1);
          const derniere = page.elements[0];
          if (derniere) {
            aller(`/predictions/${derniere.id}`);
          } else {
            notifier("Vous n'avez pas encore de prédiction.", "erreur");
            aller("/predire");
          }
        } catch (error) {
          notifier(error.message || "Impossible d'ouvrir le dernier résultat.", "erreur");
        }
      }
    },
    [aller, basculerBarre, deconnecter, notifier],
  );

  if (!pret) {
    return (
      <div className="toile">
        <Chargement texte="Chargement de la session…" />
      </div>
    );
  }

  if (!utilisateur) {
    return (
      <div className="porte-toile">
        <div className="porte-fenetre">
          <div className="porte-barre" aria-hidden="true">
            <span />
            <span />
            <span />
          </div>
          <div className="porte-corps">
            <main className="porte-form">
              <Marque vers="/connexion" />
              <div className="porte-centre">{children}</div>
              <p className="porte-copyright">© EduSmart {new Date().getFullYear()}</p>
            </main>
            <aside className="porte-visuel">
              <VisuelChemin />
            </aside>
          </div>
        </div>
      </div>
    );
  }

  const admin = role === ROLE_ADMIN;
  const tiroirOuvert = mobile && tiroir === route.chemin;

  return (
    <div className="toile">
      <a className="lien-evitement" href="#contenu">
        Aller au contenu
      </a>
      <div className={`cadre${replie && !mobile ? " cadre-replie" : ""}`}>
        <Rail
          role={role}
          utilisateur={utilisateur}
          replie={replie}
          mobile={mobile}
          ouvert={tiroirOuvert}
          onBasculer={basculerBarre}
          onFermer={() => setTiroir(null)}
          deconnecter={deconnecter}
        />
        {mobile && (
          <button
            type="button"
            className={`tiroir-fond${tiroirOuvert ? " visible" : ""}`}
            aria-label="Fermer le menu"
            tabIndex={-1}
            onClick={() => setTiroir(null)}
          />
        )}
        <div className="colonne-principale" inert={tiroirOuvert || undefined}>
          <header className="entete">
            {mobile && (
              <button
                type="button"
                className="bouton-icone entete-menu"
                onClick={() => setTiroir(route.chemin)}
                aria-label="Ouvrir le menu"
                aria-expanded={tiroirOuvert}
                aria-controls="menu-principal"
              >
                <Icone nom="menu" />
              </button>
            )}
            <div className="entete-titre">
              <h1>{titre}</h1>
              {sousTitre && <p>{sousTitre}</p>}
            </div>
            <div className="entete-outils">
              <button
                type="button"
                className="bouton-palette"
                onClick={() => setPalette(true)}
                aria-keyshortcuts="Control+K"
                aria-label="Aller à une page ou lancer une action (Ctrl + K)"
              >
                <Icone nom="loupe" />
                <span>Aller à…</span>
                <kbd>Ctrl K</kbd>
              </button>
              {!admin && route.page !== "assistant" && <PoserQuestion />}
            </div>
          </header>
          <main id="contenu" key={route.chemin} className="app-main" ref={principal} tabIndex={-1}>
            {children}
          </main>
        </div>
      </div>
      {palette && <Palette role={role} onFermer={() => setPalette(false)} executer={executer} />}
    </div>
  );
}
