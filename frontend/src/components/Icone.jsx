const TRAITS = {
  grille: (
    <>
      <rect x="4" y="4" width="7" height="7" rx="1.5" />
      <rect x="13" y="4" width="7" height="7" rx="1.5" />
      <rect x="4" y="13" width="7" height="7" rx="1.5" />
      <rect x="13" y="13" width="7" height="7" rx="1.5" />
    </>
  ),
  cible: (
    <>
      <circle cx="12" cy="12" r="8" />
      <circle cx="12" cy="12" r="3" />
    </>
  ),
  liste: (
    <>
      <path d="M8 7h12M8 12h12M8 17h12" />
      <path d="M4 7h.01M4 12h.01M4 17h.01" />
    </>
  ),
  courbe: <path d="M4 18l5-6 4 3 7-9" />,
  bulle: <path d="M5 16.5V7.5A2.5 2.5 0 0 1 7.5 5h9A2.5 2.5 0 0 1 19 7.5v6A2.5 2.5 0 0 1 16.5 16H9l-4 3z" />,
  personne: (
    <>
      <circle cx="12" cy="8" r="3" />
      <path d="M6 19c1.2-3 3.2-4.5 6-4.5S16.8 16 18 19" />
    </>
  ),
  groupe: (
    <>
      <circle cx="9" cy="8" r="3" />
      <path d="M3.5 19c.8-3 2.8-4.5 5.5-4.5s4.7 1.5 5.5 4.5" />
      <path d="M15.5 5.5a3 3 0 0 1 0 5.5M17 14.7c1.7.5 2.9 1.9 3.5 4.3" />
    </>
  ),
  drapeau: <path d="M6 21V4M6 5h11l-2 4 2 4H6" />,
  dossier: <path d="M4 7.5A1.5 1.5 0 0 1 5.5 6H10l2 2h6.5A1.5 1.5 0 0 1 20 9.5v8a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 17.5z" />,
  barres: <path d="M5 19V11M10 19V6M15 19v-5M20 19V9M3 19h18" />,
  puce: (
    <>
      <rect x="7" y="7" width="10" height="10" rx="2" />
      <path d="M10 3v4M14 3v4M10 17v4M14 17v4M3 10h4M3 14h4M17 10h4M17 14h4" />
    </>
  ),
  sortie: <path d="M10 7V5H5v14h5v-2M10 12h9M16 9l3 3-3 3" />,
  fleche: <path d="M5 12h13M13 7l5 5-5 5" />,
  eclair: <path d="M13 3L5 13.5h6L10 21l8-10.5h-6z" />,
  panneau: (
    <>
      <rect x="3.5" y="4.5" width="17" height="15" rx="2.5" />
      <path d="M9.5 4.5v15" />
    </>
  ),
  menu: <path d="M4 7h16M4 12h16M4 17h16" />,
  loupe: (
    <>
      <circle cx="11" cy="11" r="6" />
      <path d="M20 20l-4.5-4.5" />
    </>
  ),
  fermer: <path d="M6 6l12 12M18 6L6 18" />,
};

/** Icône décorative (le nom de la page est toujours écrit à côté). */
export function Icone({ nom }) {
  return (
    <svg className="icone-svg" viewBox="0 0 24 24" aria-hidden="true">
      {TRAITS[nom]}
    </svg>
  );
}
