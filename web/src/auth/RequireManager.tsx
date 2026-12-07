import type { ReactNode } from "react";
import { Navigate } from "react-router-dom";
import { RoleUtilisateur } from "../api/types";
import { useAuth } from "./AuthContext";

/** Garde-fou de rôle pour l'app web manager (voir docs/phase/phase-35-app-web-fondations.md,
 * "l'app web est manager-only à ce stade") — un compte `ADMIN` ou `EMPLOYE` s'authentifie mais
 * n'obtient jamais l'interface, cohérent avec `RESPONSABLE_LOGISTIQUE` déjà seul autorisé à
 * écrire côté API (voir `api/security.py::exiger_role`).
 */
export function RequireManager({ children }: { children: ReactNode }) {
  const { statut, utilisateur } = useAuth();

  if (statut === "chargement") {
    return <p>Chargement...</p>;
  }
  if (statut === "non_authentifie") {
    return <Navigate to="/connexion" replace />;
  }
  if (utilisateur?.role !== RoleUtilisateur.RESPONSABLE_LOGISTIQUE) {
    return (
      <p role="alert">
        Accès refusé : cette application est réservée au responsable logistique.
      </p>
    );
  }
  return <>{children}</>;
}
