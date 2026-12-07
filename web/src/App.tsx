import { Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./auth/AuthContext";
import { RequireManager } from "./auth/RequireManager";
import { AppLayout } from "./layout/AppLayout";
import { AValiderPage } from "./pages/AValiderPage";
import { BlocsPage } from "./pages/BlocsPage";
import { BoitesPage } from "./pages/BoitesPage";
import { CalculsPage } from "./pages/CalculsPage";
import { CamionsPage } from "./pages/CamionsPage";
import { ClientsPage } from "./pages/ClientsPage";
import { ComptesEquipePage } from "./pages/ComptesEquipePage";
import { EmployesPage } from "./pages/EmployesPage";
import { JourneesPage } from "./pages/JourneesPage";
import { LieuxPage } from "./pages/LieuxPage";
import { LoginPage } from "./pages/LoginPage";
import { MissionsPage } from "./pages/MissionsPage";
import { ParametresPage } from "./pages/ParametresPage";
import { PertesAValiderPage } from "./pages/PertesAValiderPage";
import { ProduitsPage } from "./pages/ProduitsPage";
import { StatistiquesPage } from "./pages/StatistiquesPage";

export function App() {
  return (
    <AuthProvider>
      <Routes>
        <Route path="/connexion" element={<LoginPage />} />
        <Route
          path="/"
          element={
            <RequireManager>
              <AppLayout />
            </RequireManager>
          }
        >
          <Route index element={<Navigate to="/camions" replace />} />
          <Route path="camions" element={<CamionsPage />} />
          <Route path="produits" element={<ProduitsPage />} />
          <Route path="boites" element={<BoitesPage />} />
          <Route path="blocs" element={<BlocsPage />} />
          <Route path="clients" element={<ClientsPage />} />
          <Route path="lieux" element={<LieuxPage />} />
          <Route path="journees" element={<JourneesPage />} />
          <Route path="employes" element={<EmployesPage />} />
          <Route path="missions" element={<MissionsPage />} />
          <Route path="pertes-a-valider" element={<PertesAValiderPage />} />
          <Route path="a-valider" element={<AValiderPage />} />
          <Route path="comptes-equipe" element={<ComptesEquipePage />} />
          <Route path="statistiques" element={<StatistiquesPage />} />
          <Route path="calculs" element={<CalculsPage />} />
          <Route path="parametres" element={<ParametresPage />} />
        </Route>
      </Routes>
    </AuthProvider>
  );
}
