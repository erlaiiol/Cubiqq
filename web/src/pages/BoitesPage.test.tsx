import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { boitesApi } from "../api/boites";
import { produitsApi } from "../api/produits";
import type { Boite, Produit } from "../api/types";
import { BoitesPage } from "./BoitesPage";

vi.mock("../api/boites", () => ({
  boitesApi: {
    lister: vi.fn(),
    creer: vi.fn(),
    modifier: vi.fn(),
    mettreALaCorbeille: vi.fn(),
    restaurer: vi.fn(),
  },
}));

vi.mock("../api/produits", () => ({
  produitsApi: {
    lister: vi.fn(),
  },
}));

const PRODUIT_EXEMPLE: Produit = {
  id: "prod1",
  nom: "Produit 1",
  poids_unitaire_kg: 2,
  longueur_cm: 30,
  largeur_cm: 20,
  hauteur_cm: 10,
  stock_total: 100,
  prix_achat_unitaire_eur: 5,
  prix_vente_unitaire_eur: 9,
  supprime_le: null,
  cree_le: "2026-01-01T00:00:00Z",
  modifie_le: "2026-01-01T00:00:00Z",
};

const BOITE_EXEMPLE: Boite = {
  id: "b1",
  nom: "Boîte 1",
  longueur_cm: 40,
  largeur_cm: 30,
  hauteur_cm: 25,
  poids_kg: 1,
  stock_total: 50,
  capacites: [{ produit_id: "prod1", quantite_max: 10 }],
  prix_unitaire_eur: 3,
  supprime_le: null,
  cree_le: "2026-01-01T00:00:00Z",
  modifie_le: "2026-01-01T00:00:00Z",
};

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(produitsApi.lister).mockResolvedValue([PRODUIT_EXEMPLE]);
});

describe("BoitesPage", () => {
  it("affiche les boîtes chargées avec leurs capacités", async () => {
    vi.mocked(boitesApi.lister).mockResolvedValue([BOITE_EXEMPLE]);
    render(<BoitesPage />);
    expect(await screen.findByText("Boîte 1")).toBeInTheDocument();
    expect(screen.getByText("Produit 1 ×10")).toBeInTheDocument();
  });

  it("affiche un message quand la liste est vide", async () => {
    vi.mocked(boitesApi.lister).mockResolvedValue([]);
    render(<BoitesPage />);
    expect(await screen.findByText("Aucune boîte pour l'instant.")).toBeInTheDocument();
  });

  it("crée une boîte via le formulaire d'ajout", async () => {
    vi.mocked(boitesApi.lister).mockResolvedValue([]);
    vi.mocked(boitesApi.creer).mockResolvedValue({ ...BOITE_EXEMPLE, id: "b2", nom: "Boîte 2", capacites: [] });
    const utilisateurEvenement = userEvent.setup();

    render(<BoitesPage />);
    await screen.findByText("Aucune boîte pour l'instant.");

    await utilisateurEvenement.click(screen.getByText("Nouvelle boîte"));
    await utilisateurEvenement.type(screen.getByLabelText("Nom"), "Boîte 2");
    await utilisateurEvenement.click(screen.getByText("Enregistrer"));

    await waitFor(() => expect(boitesApi.creer).toHaveBeenCalled());
    expect(await screen.findByText("Boîte 2")).toBeInTheDocument();
  });

  it("modifie une boîte existante", async () => {
    vi.mocked(boitesApi.lister).mockResolvedValue([BOITE_EXEMPLE]);
    vi.mocked(boitesApi.modifier).mockResolvedValue({ ...BOITE_EXEMPLE, nom: "Boîte modifiée" });
    const utilisateurEvenement = userEvent.setup();

    render(<BoitesPage />);
    await screen.findByText("Boîte 1");

    await utilisateurEvenement.click(screen.getByText("Modifier"));
    fireEvent.change(screen.getByLabelText("Nom"), { target: { value: "Boîte modifiée" } });
    await utilisateurEvenement.click(screen.getByText("Enregistrer"));

    await waitFor(() =>
      expect(boitesApi.modifier).toHaveBeenCalledWith(
        "b1",
        expect.objectContaining({ nom: "Boîte modifiée" }),
      ),
    );
    expect(await screen.findByText("Boîte modifiée")).toBeInTheDocument();
  });

  it("ajoute une capacité depuis l'éditeur", async () => {
    vi.mocked(boitesApi.lister).mockResolvedValue([{ ...BOITE_EXEMPLE, capacites: [] }]);
    const utilisateurEvenement = userEvent.setup();

    render(<BoitesPage />);
    await screen.findByText("Boîte 1");

    await utilisateurEvenement.click(screen.getByText("Modifier"));
    await utilisateurEvenement.click(screen.getByText("+ Capacité"));

    expect(screen.getByLabelText("Produit")).toBeInTheDocument();
    expect(screen.getByLabelText("Quantité max")).toHaveValue(1);
  });

  it("met une boîte à la corbeille après confirmation", async () => {
    vi.mocked(boitesApi.lister).mockResolvedValue([BOITE_EXEMPLE]);
    vi.mocked(boitesApi.mettreALaCorbeille).mockResolvedValue({
      ...BOITE_EXEMPLE,
      supprime_le: "2026-01-02T00:00:00Z",
    });
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const utilisateurEvenement = userEvent.setup();

    render(<BoitesPage />);
    await screen.findByText("Boîte 1");
    await utilisateurEvenement.click(screen.getByText("Supprimer"));

    await waitFor(() => expect(boitesApi.mettreALaCorbeille).toHaveBeenCalledWith("b1"));
    await waitFor(() => expect(screen.queryByText("Boîte 1")).not.toBeInTheDocument());
  });
});
