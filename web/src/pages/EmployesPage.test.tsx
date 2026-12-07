import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { employesApi } from "../api/employes";
import type { Employe, HabiliteEmploye, IndisponibiliteEmploye } from "../api/types";
import { EmployesPage } from "./EmployesPage";

vi.mock("../api/employes", () => ({
  employesApi: {
    lister: vi.fn(),
    creer: vi.fn(),
    modifier: vi.fn(),
    mettreALaCorbeille: vi.fn(),
    restaurer: vi.fn(),
    listerHabilitations: vi.fn(),
    creerHabilitation: vi.fn(),
    supprimerHabilitation: vi.fn(),
    listerIndisponibilites: vi.fn(),
    creerIndisponibilite: vi.fn(),
    supprimerIndisponibilite: vi.fn(),
  },
}));

const EMPLOYE_EXEMPLE: Employe = {
  id: "e1",
  nom: "Alice",
  telephone: "0600000000",
  taux_horaire_eur: 15,
  supprime_le: null,
  cree_le: "2026-01-01T00:00:00Z",
  modifie_le: "2026-01-01T00:00:00Z",
};

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(employesApi.listerHabilitations).mockResolvedValue([]);
  vi.mocked(employesApi.listerIndisponibilites).mockResolvedValue([]);
});

describe("EmployesPage", () => {
  it("affiche les employés chargés", async () => {
    vi.mocked(employesApi.lister).mockResolvedValue([EMPLOYE_EXEMPLE]);
    render(<EmployesPage />);
    expect(await screen.findByText("Alice")).toBeInTheDocument();
  });

  it("affiche un message quand la liste est vide", async () => {
    vi.mocked(employesApi.lister).mockResolvedValue([]);
    render(<EmployesPage />);
    expect(await screen.findByText("Aucun employé pour l'instant.")).toBeInTheDocument();
  });

  it("crée un employé via le formulaire d'ajout", async () => {
    vi.mocked(employesApi.lister).mockResolvedValue([]);
    vi.mocked(employesApi.creer).mockResolvedValue({ ...EMPLOYE_EXEMPLE, id: "e2", nom: "Bob" });
    const utilisateurEvenement = userEvent.setup();

    render(<EmployesPage />);
    await screen.findByText("Aucun employé pour l'instant.");

    await utilisateurEvenement.click(screen.getByText("Nouvel employé"));
    await utilisateurEvenement.type(screen.getByLabelText("Nom"), "Bob");
    await utilisateurEvenement.click(screen.getByText("Enregistrer"));

    await waitFor(() => expect(employesApi.creer).toHaveBeenCalled());
    expect(await screen.findByText("Bob")).toBeInTheDocument();
  });

  it("met un employé à la corbeille après confirmation", async () => {
    vi.mocked(employesApi.lister).mockResolvedValue([EMPLOYE_EXEMPLE]);
    vi.mocked(employesApi.mettreALaCorbeille).mockResolvedValue({
      ...EMPLOYE_EXEMPLE,
      supprime_le: "2026-09-22T00:00:00Z",
    });
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const utilisateurEvenement = userEvent.setup();

    render(<EmployesPage />);
    await screen.findByText("Alice");
    await utilisateurEvenement.click(screen.getByText("Supprimer"));

    await waitFor(() => expect(employesApi.mettreALaCorbeille).toHaveBeenCalledWith("e1"));
    await waitFor(() => expect(screen.queryByText("Alice")).not.toBeInTheDocument());
  });

  it("ouvre le panneau de ressources et ajoute une habilitation", async () => {
    vi.mocked(employesApi.lister).mockResolvedValue([EMPLOYE_EXEMPLE]);
    const habilitation: HabiliteEmploye = {
      id: "h1",
      employe_id: "e1",
      libelle: "CACES 3",
      expire_le: "2027-01-01",
      cree_le: "2026-01-01T00:00:00Z",
    };
    vi.mocked(employesApi.creerHabilitation).mockResolvedValue(habilitation);
    const utilisateurEvenement = userEvent.setup();

    render(<EmployesPage />);
    await screen.findByText("Alice");
    await utilisateurEvenement.click(screen.getByText("Ressources"));
    await screen.findByText("Aucune habilitation pour l'instant.");

    await utilisateurEvenement.type(screen.getByLabelText("Libellé de l'habilitation"), "CACES 3");
    await utilisateurEvenement.click(screen.getAllByRole("button", { name: "Ajouter" })[0]);

    await waitFor(() =>
      expect(employesApi.creerHabilitation).toHaveBeenCalledWith("e1", expect.objectContaining({ libelle: "CACES 3" })),
    );
    expect(await screen.findByText(/CACES 3/)).toBeInTheDocument();
  });

  it("ajoute une indisponibilité depuis le panneau de ressources", async () => {
    vi.mocked(employesApi.lister).mockResolvedValue([EMPLOYE_EXEMPLE]);
    const indispo: IndisponibiliteEmploye = {
      id: "i1",
      employe_id: "e1",
      debut_le: "2026-10-01",
      fin_le: "2026-10-05",
      motif: "Congés",
      cree_le: "2026-01-01T00:00:00Z",
    };
    vi.mocked(employesApi.creerIndisponibilite).mockResolvedValue(indispo);
    const utilisateurEvenement = userEvent.setup();

    render(<EmployesPage />);
    await screen.findByText("Alice");
    await utilisateurEvenement.click(screen.getByText("Ressources"));
    await screen.findByText("Aucune indisponibilité pour l'instant.");

    fireEvent.change(screen.getByLabelText("Début de l'indisponibilité"), { target: { value: "2026-10-01" } });
    fireEvent.change(screen.getByLabelText("Fin de l'indisponibilité"), { target: { value: "2026-10-05" } });
    const boutonsAjouter = screen.getAllByRole("button", { name: "Ajouter" });
    await utilisateurEvenement.click(boutonsAjouter[boutonsAjouter.length - 1]);

    await waitFor(() => expect(employesApi.creerIndisponibilite).toHaveBeenCalledWith("e1", expect.any(Object)));
    expect(await screen.findByText(/Congés/)).toBeInTheDocument();
  });
});
