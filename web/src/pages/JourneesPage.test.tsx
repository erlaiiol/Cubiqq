import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { journeesApi } from "../api/journees";
import type { Journee } from "../api/types";
import { JourneesPage } from "./JourneesPage";

vi.mock("../api/journees", () => ({
  journeesApi: {
    lister: vi.fn(),
    creer: vi.fn(),
    modifier: vi.fn(),
    mettreALaCorbeille: vi.fn(),
    restaurer: vi.fn(),
  },
}));

const JOURNEE_EXEMPLE: Journee = {
  id: "j1",
  date: "2026-09-20",
  supprime_le: null,
  cree_le: "2026-01-01T00:00:00Z",
  modifie_le: "2026-01-01T00:00:00Z",
};

beforeEach(() => {
  vi.clearAllMocks();
});

describe("JourneesPage", () => {
  it("affiche les journées chargées", async () => {
    vi.mocked(journeesApi.lister).mockResolvedValue([JOURNEE_EXEMPLE]);
    render(<JourneesPage />);
    expect(await screen.findByText("2026-09-20")).toBeInTheDocument();
  });

  it("affiche un message quand la liste est vide", async () => {
    vi.mocked(journeesApi.lister).mockResolvedValue([]);
    render(<JourneesPage />);
    expect(await screen.findByText("Aucune journée pour l'instant.")).toBeInTheDocument();
  });

  it("crée une journée via le formulaire d'ajout", async () => {
    vi.mocked(journeesApi.lister).mockResolvedValue([]);
    vi.mocked(journeesApi.creer).mockResolvedValue({ ...JOURNEE_EXEMPLE, id: "j2", date: "2026-09-21" });
    const utilisateurEvenement = userEvent.setup();

    render(<JourneesPage />);
    await screen.findByText("Aucune journée pour l'instant.");

    await utilisateurEvenement.click(screen.getByText("Nouvelle journée"));
    fireEvent.change(screen.getByLabelText("Date"), { target: { value: "2026-09-21" } });
    await utilisateurEvenement.click(screen.getByText("Enregistrer"));

    await waitFor(() => expect(journeesApi.creer).toHaveBeenCalledWith({ date: "2026-09-21" }));
    expect(await screen.findByText("2026-09-21")).toBeInTheDocument();
  });

  it("met une journée à la corbeille après confirmation", async () => {
    vi.mocked(journeesApi.lister).mockResolvedValue([JOURNEE_EXEMPLE]);
    vi.mocked(journeesApi.mettreALaCorbeille).mockResolvedValue({
      ...JOURNEE_EXEMPLE,
      supprime_le: "2026-09-22T00:00:00Z",
    });
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const utilisateurEvenement = userEvent.setup();

    render(<JourneesPage />);
    await screen.findByText("2026-09-20");
    await utilisateurEvenement.click(screen.getByText("Supprimer"));

    await waitFor(() => expect(journeesApi.mettreALaCorbeille).toHaveBeenCalledWith("j1"));
    await waitFor(() => expect(screen.queryByText("2026-09-20")).not.toBeInTheDocument());
  });
});
