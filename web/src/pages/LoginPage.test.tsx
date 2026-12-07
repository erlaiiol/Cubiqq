import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import * as AuthContextModule from "../auth/AuthContext";
import { LoginPage } from "./LoginPage";

function simulerAuth(connecter = vi.fn()) {
  vi.spyOn(AuthContextModule, "useAuth").mockReturnValue({
    statut: "non_authentifie",
    utilisateur: null,
    connecter,
    deconnecter: vi.fn(),
  });
  return connecter;
}

function rendre() {
  return render(
    <MemoryRouter>
      <LoginPage />
    </MemoryRouter>,
  );
}

describe("LoginPage", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it("n'affiche pas le bouton de démonstration sans compte démo configuré (dev/prod)", () => {
    simulerAuth();
    rendre();
    expect(screen.queryByText("Découvrir avec le compte démo")).not.toBeInTheDocument();
  });

  it("n'affiche pas le bouton si seul l'email démo est configuré", () => {
    vi.stubEnv("VITE_DEMO_EMAIL", "demo@cubiqq.app");
    simulerAuth();
    rendre();
    expect(screen.queryByText("Découvrir avec le compte démo")).not.toBeInTheDocument();
  });

  it("affiche le bouton et connecte en un clic avec le compte démo quand il est configuré", async () => {
    vi.stubEnv("VITE_DEMO_EMAIL", "demo@cubiqq.app");
    vi.stubEnv("VITE_DEMO_MOT_DE_PASSE", "demo12345");
    const connecter = simulerAuth();
    rendre();

    fireEvent.click(screen.getByText("Découvrir avec le compte démo"));

    await waitFor(() => expect(connecter).toHaveBeenCalledWith("demo@cubiqq.app", "demo12345"));
    // Le formulaire email/mot de passe reste vide : le clic n'a pas nécessité de saisie.
    expect(screen.getByLabelText("Email")).toHaveValue("");
  });

  it("affiche l'erreur retournée si la connexion démo échoue", async () => {
    vi.stubEnv("VITE_DEMO_EMAIL", "demo@cubiqq.app");
    vi.stubEnv("VITE_DEMO_MOT_DE_PASSE", "demo12345");
    const connecter = vi.fn().mockRejectedValue(new Error("hors service"));
    simulerAuth(connecter);
    rendre();

    fireEvent.click(screen.getByText("Découvrir avec le compte démo"));

    expect(await screen.findByRole("alert")).toHaveTextContent("Connexion impossible.");
  });
});
