import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { modifierPreferences } from "../api/auth";
import { entrepriseApi } from "../api/entreprise";
import { RoleUtilisateur } from "../api/types";
import { ParametresPage } from "./ParametresPage";

vi.mock("../api/entreprise", () => ({
  entrepriseApi: {
    urlLogo: vi.fn(),
    definirLogo: vi.fn(),
    supprimerLogo: vi.fn(),
  },
}));

vi.mock("../api/auth", () => ({
  modifierPreferences: vi.fn(),
}));

vi.mock("../auth/AuthContext", () => ({
  useAuth: () => ({
    utilisateur: {
      id: "u1",
      email: "manager@cubiqq.app",
      role: RoleUtilisateur.RESPONSABLE_LOGISTIQUE,
      marge_cm: null,
      marge_volume_ratio: null,
    },
  }),
}));

beforeEach(() => {
  vi.clearAllMocks();
});

describe("ParametresPage", () => {
  it("affiche l'absence de logo", async () => {
    vi.mocked(entrepriseApi.urlLogo).mockResolvedValue(null);
    render(<ParametresPage />);
    expect(await screen.findByText("Aucun logo configuré.")).toBeInTheDocument();
  });

  it("affiche le logo existant", async () => {
    vi.mocked(entrepriseApi.urlLogo).mockResolvedValue("blob:fake-logo");
    render(<ParametresPage />);
    expect(await screen.findByAltText("Logo de l'entreprise")).toBeInTheDocument();
  });

  it("téléverse un nouveau logo", async () => {
    vi.mocked(entrepriseApi.urlLogo).mockResolvedValueOnce(null).mockResolvedValueOnce("blob:nouveau-logo");
    vi.mocked(entrepriseApi.definirLogo).mockResolvedValue(undefined);
    const utilisateurEvenement = userEvent.setup();
    const fichier = new File(["contenu"], "logo.png", { type: "image/png" });

    render(<ParametresPage />);
    await screen.findByText("Aucun logo configuré.");

    await utilisateurEvenement.upload(screen.getByLabelText("Choisir un logo"), fichier);

    await waitFor(() => expect(entrepriseApi.definirLogo).toHaveBeenCalledWith(fichier));
    expect(await screen.findByAltText("Logo de l'entreprise")).toBeInTheDocument();
  });

  it("supprime le logo après confirmation", async () => {
    vi.mocked(entrepriseApi.urlLogo).mockResolvedValue("blob:fake-logo");
    vi.mocked(entrepriseApi.supprimerLogo).mockResolvedValue(undefined);
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const utilisateurEvenement = userEvent.setup();

    render(<ParametresPage />);
    await screen.findByAltText("Logo de l'entreprise");
    await utilisateurEvenement.click(screen.getByText("Supprimer le logo"));

    await waitFor(() => expect(entrepriseApi.supprimerLogo).toHaveBeenCalled());
    expect(await screen.findByText("Aucun logo configuré.")).toBeInTheDocument();
  });

  it("personnalise et enregistre les marges de sécurité", async () => {
    vi.mocked(entrepriseApi.urlLogo).mockResolvedValue(null);
    vi.mocked(modifierPreferences).mockResolvedValue({
      id: "u1",
      email: "manager@cubiqq.app",
      role: RoleUtilisateur.RESPONSABLE_LOGISTIQUE,
      marge_cm: 5,
      marge_volume_ratio: 0.9,
    });
    const utilisateurEvenement = userEvent.setup();

    render(<ParametresPage />);
    await screen.findByText("Aucun logo configuré.");

    await utilisateurEvenement.click(screen.getByText(/Personnaliser/));
    fireEvent.change(screen.getByLabelText("Marge de sécurité (cm)"), { target: { value: "5" } });
    fireEvent.change(screen.getByLabelText("Marge volume (%)"), { target: { value: "10" } });
    await utilisateurEvenement.click(screen.getByRole("button", { name: "Enregistrer" }));

    await waitFor(() => expect(modifierPreferences).toHaveBeenCalledWith(5, 0.9));
    expect(await screen.findByText("Préférences enregistrées.")).toBeInTheDocument();
  });
});
