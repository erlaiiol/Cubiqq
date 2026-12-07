import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { RoleUtilisateur } from "../api/types";
import { AuthProvider, useAuth } from "./AuthContext";

function ConsommateurAuth() {
  const { statut, utilisateur, connecter, deconnecter } = useAuth();
  return (
    <div>
      <p data-testid="statut">{statut}</p>
      <p data-testid="email">{utilisateur?.email ?? ""}</p>
      <button onClick={() => void connecter("manager@cubiqq.fr", "motdepasse")}>Connexion</button>
      <button onClick={deconnecter}>Déconnexion</button>
    </div>
  );
}

function reponseJson(corps: unknown, statut = 200): Promise<Response> {
  return Promise.resolve(new Response(JSON.stringify(corps), { status: statut }));
}

const PROFIL_MANAGER = {
  id: "u1",
  email: "manager@cubiqq.fr",
  role: RoleUtilisateur.RESPONSABLE_LOGISTIQUE,
  marge_cm: null,
  marge_volume_ratio: null,
};

beforeEach(() => {
  localStorage.clear();
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("AuthProvider", () => {
  it("démarre non authentifié sans jeton stocké", async () => {
    vi.stubGlobal("fetch", vi.fn());

    render(
      <AuthProvider>
        <ConsommateurAuth />
      </AuthProvider>,
    );

    await waitFor(() => expect(screen.getByTestId("statut")).toHaveTextContent("non_authentifie"));
  });

  it("efface un jeton stocké invalide (401 sur /auth/moi)", async () => {
    localStorage.setItem("cubiqq_jeton", "jeton-expire");
    vi.stubGlobal(
      "fetch",
      vi.fn(() => reponseJson({ detail: "Identifiants invalides." }, 401)),
    );

    render(
      <AuthProvider>
        <ConsommateurAuth />
      </AuthProvider>,
    );

    await waitFor(() => expect(screen.getByTestId("statut")).toHaveTextContent("non_authentifie"));
    expect(localStorage.getItem("cubiqq_jeton")).toBeNull();
  });

  it("connecte l'utilisateur et stocke le jeton après une connexion réussie", async () => {
    const fetchMock = vi.fn((url: string | URL | Request) => {
      const chemin = url.toString();
      if (chemin.endsWith("/auth/connexion")) {
        return reponseJson({ access_token: "jeton-test", token_type: "bearer" });
      }
      if (chemin.endsWith("/auth/moi")) {
        return reponseJson(PROFIL_MANAGER);
      }
      throw new Error(`URL non mockée : ${chemin}`);
    });
    vi.stubGlobal("fetch", fetchMock);

    const utilisateurEvenement = userEvent.setup();
    render(
      <AuthProvider>
        <ConsommateurAuth />
      </AuthProvider>,
    );
    await waitFor(() => expect(screen.getByTestId("statut")).toHaveTextContent("non_authentifie"));

    await utilisateurEvenement.click(screen.getByText("Connexion"));

    await waitFor(() => expect(screen.getByTestId("statut")).toHaveTextContent("authentifie"));
    expect(screen.getByTestId("email")).toHaveTextContent("manager@cubiqq.fr");
    expect(localStorage.getItem("cubiqq_jeton")).toBe("jeton-test");
  });

  it("efface le jeton et repasse non authentifié après déconnexion", async () => {
    localStorage.setItem("cubiqq_jeton", "jeton-existant");
    vi.stubGlobal(
      "fetch",
      vi.fn(() => reponseJson(PROFIL_MANAGER)),
    );

    const utilisateurEvenement = userEvent.setup();
    render(
      <AuthProvider>
        <ConsommateurAuth />
      </AuthProvider>,
    );
    await waitFor(() => expect(screen.getByTestId("statut")).toHaveTextContent("authentifie"));

    await utilisateurEvenement.click(screen.getByText("Déconnexion"));

    expect(screen.getByTestId("statut")).toHaveTextContent("non_authentifie");
    expect(localStorage.getItem("cubiqq_jeton")).toBeNull();
  });
});
