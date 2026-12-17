import { useEffect } from "react";

import { AuthProvider, useAuth } from "./auth";
import { ConfirmationProvider } from "./components/Confirmation";
import { Chargement } from "./components/Etats";
import { Lien } from "./components/Lien";
import { NotificationProvider } from "./components/Notification";
import { AppLayout } from "./layouts/AppLayout";
import { ACCUEIL, redirection } from "./lib/routes";
import { NavigationProvider, useNavigation } from "./navigation";
import { AccompagnementPage } from "./pages/admin/AccompagnementPage";
import { ComptesPage } from "./pages/admin/ComptesPage";
import { DonneesPage } from "./pages/admin/DonneesPage";
import { EnquetePage } from "./pages/admin/EnquetePage";
import { ModelePage } from "./pages/admin/ModelePage";
import { PredictionsAdminPage } from "./pages/admin/PredictionsAdminPage";
import { VueEnsemblePage } from "./pages/admin/VueEnsemblePage";
import { AccueilPage } from "./pages/AccueilPage";
import { AssistantPage } from "./pages/AssistantPage";
import { ConnexionPage, InscriptionPage, OubliPage, ReinitialiserPage } from "./pages/AuthPages";
import { HistoriquePage } from "./pages/HistoriquePage";
import { FormulairePredictionPage, PredictionPage } from "./pages/PredictionPages";
import { ProfilPage } from "./pages/ProfilPage";
import { ProgresPage } from "./pages/ProgresPage";

const PAGES = {
  accueil: AccueilPage,
  connexion: ConnexionPage,
  inscription: InscriptionPage,
  oublie: OubliPage,
  reinitialiser: ReinitialiserPage,
  predire: FormulairePredictionPage,
  historique: HistoriquePage,
  progres: ProgresPage,
  assistant: AssistantPage,
  profil: ProfilPage,
  "admin-accueil": VueEnsemblePage,
  "admin-accompagnement": AccompagnementPage,
  "admin-comptes": ComptesPage,
  "admin-predictions": PredictionsAdminPage,
  "admin-donnees": DonneesPage,
  "admin-enquete": EnquetePage,
  "admin-modele": ModelePage,
};

function Ecran() {
  const { route, aller } = useNavigation();
  const { utilisateur, pret } = useAuth();
  // Garde de rôle : une page de l'autre espace (même tapée à la main) renvoie à l'accueil du bon rôle.
  // Le backend refuse de toute façon les données réservées (403).
  const vers = pret ? redirection(route, utilisateur?.role) : null;

  useEffect(() => {
    if (vers) {
      aller(vers, { remplacer: true });
    }
  }, [vers, aller]);

  if (!pret || vers) {
    return <Chargement />;
  }

  if (route.page === "prediction") {
    return <PredictionPage id={route.id} />;
  }
  const Page = PAGES[route.page];
  if (Page) {
    return <Page />;
  }
  return (
    <section className="panel">
      <h2>Cette page n&apos;existe pas</h2>
      <p>L&apos;adresse est peut-être incomplète ou la page a été déplacée.</p>
      <Lien vers={ACCUEIL[utilisateur?.role] ?? "/connexion"} className="bouton">
        Revenir à l&apos;accueil
      </Lien>
    </section>
  );
}

export default function App() {
  return (
    <NavigationProvider>
      <NotificationProvider>
        <ConfirmationProvider>
          <AuthProvider>
            <AppLayout>
              <Ecran />
            </AppLayout>
          </AuthProvider>
        </ConfirmationProvider>
      </NotificationProvider>
    </NavigationProvider>
  );
}
