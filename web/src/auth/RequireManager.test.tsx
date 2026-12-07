import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { RoleUtilisateur } from "../api/types";
import * as AuthContextModule from "./AuthContext";
import { RequireManager } from "./RequireManager";

function simulerAuth(valeur: Partial<ReturnType<typeof AuthContextModule.useAuth>>): void {
  vi.spyOn(AuthContextModule, "useAuth").mockReturnValue({
    statut: "authentifie",
    utilisateur: null,
    connecter: vi.fn(),
    deconnecter: vi.fn(),
    ...valeur,
  });
}

function rendreAvecRoutes() {
  return render(
    <MemoryRouter initialEntries={["/"]}>
      <Routes>
        <Route path="/connexion" element={<p>Page de connexion</p>} />
        <Route
          path="/"
          element={
            <RequireManager>
              <p>Contenu protégé</p>
            </RequireManager>
          }
        />
      </Routes>
    </MemoryRouter>,
  );
}

describe("RequireManager", () => {
  it("affiche un état de chargement tant que le statut n'est pas connu", () => {
    simulerAuth({ statut: "chargement" });
    rendreAvecRoutes();
    expect(screen.getByText("Chargement...")).toBeInTheDocument();
  });

  it("redirige vers /connexion si non authentifié", () => {
    simulerAuth({ statut: "non_authentifie" });
    rendreAvecRoutes();
    expect(screen.getByText("Page de connexion")).toBeInTheDocument();
  });

  it("refuse l'accès à un compte EMPLOYE", () => {
    simulerAuth({
      statut: "authentifie",
      utilisateur: {
        id: "u1",
        email: "e@cubiqq.fr",
        role: RoleUtilisateur.EMPLOYE,
        marge_cm: null,
        marge_volume_ratio: null,
      },
    });
    rendreAvecRoutes();
    expect(screen.getByRole("alert")).toHaveTextContent("Accès refusé");
  });

  it("refuse l'accès à un compte ADMIN", () => {
    simulerAuth({
      statut: "authentifie",
      utilisateur: {
        id: "u1",
        email: "a@cubiqq.fr",
        role: RoleUtilisateur.ADMIN,
        marge_cm: null,
        marge_volume_ratio: null,
      },
    });
    rendreAvecRoutes();
    expect(screen.getByRole("alert")).toHaveTextContent("Accès refusé");
  });

  it("laisse passer un compte RESPONSABLE_LOGISTIQUE", () => {
    simulerAuth({
      statut: "authentifie",
      utilisateur: {
        id: "u1",
        email: "m@cubiqq.fr",
        role: RoleUtilisateur.RESPONSABLE_LOGISTIQUE,
        marge_cm: null,
        marge_volume_ratio: null,
      },
    });
    rendreAvecRoutes();
    expect(screen.getByText("Contenu protégé")).toBeInTheDocument();
  });
});
