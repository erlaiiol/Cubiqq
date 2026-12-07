import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { produitsApi } from "../api/produits";
import type { Produit } from "../api/types";
import { ProduitsPage } from "./ProduitsPage";

vi.mock("../api/produits", () => ({
  produitsApi: {
    lister: vi.fn(),
    creer: vi.fn(),
    modifier: vi.fn(),
    mettreALaCorbeille: vi.fn(),
    restaurer: vi.fn(),
  },
}));

const PRODUIT_EXEMPLE: Produit = {
  id: "p1",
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

beforeEach(() => {
  vi.clearAllMocks();
});

describe("ProduitsPage", () => {
  it("affiche les produits chargés", async () => {
    vi.mocked(produitsApi.lister).mockResolvedValue([PRODUIT_EXEMPLE]);
    render(<ProduitsPage />);
    expect(await screen.findByText("Produit 1")).toBeInTheDocument();
    expect(produitsApi.lister).toHaveBeenCalledWith(false);
  });

  it("affiche un message quand la liste est vide", async () => {
    vi.mocked(produitsApi.lister).mockResolvedValue([]);
    render(<ProduitsPage />);
    expect(await screen.findByText("Aucun produit pour l'instant.")).toBeInTheDocument();
  });

  it("crée un produit via le formulaire d'ajout", async () => {
    vi.mocked(produitsApi.lister).mockResolvedValue([]);
    vi.mocked(produitsApi.creer).mockResolvedValue({ ...PRODUIT_EXEMPLE, id: "p2", nom: "Produit 2" });
    const utilisateurEvenement = userEvent.setup();

    render(<ProduitsPage />);
    await screen.findByText("Aucun produit pour l'instant.");

    await utilisateurEvenement.click(screen.getByText("Nouveau produit"));
    await utilisateurEvenement.type(screen.getByLabelText("Nom"), "Produit 2");
    await utilisateurEvenement.click(screen.getByText("Enregistrer"));

    await waitFor(() => expect(produitsApi.creer).toHaveBeenCalled());
    expect(await screen.findByText("Produit 2")).toBeInTheDocument();
  });

  it("modifie un produit existant", async () => {
    vi.mocked(produitsApi.lister).mockResolvedValue([PRODUIT_EXEMPLE]);
    vi.mocked(produitsApi.modifier).mockResolvedValue({ ...PRODUIT_EXEMPLE, nom: "Produit modifié" });
    const utilisateurEvenement = userEvent.setup();

    render(<ProduitsPage />);
    await screen.findByText("Produit 1");

    await utilisateurEvenement.click(screen.getByText("Modifier"));
    fireEvent.change(screen.getByLabelText("Nom"), { target: { value: "Produit modifié" } });
    await utilisateurEvenement.click(screen.getByText("Enregistrer"));

    await waitFor(() =>
      expect(produitsApi.modifier).toHaveBeenCalledWith(
        "p1",
        expect.objectContaining({ nom: "Produit modifié" }),
      ),
    );
    expect(await screen.findByText("Produit modifié")).toBeInTheDocument();
  });

  it("met un produit à la corbeille après confirmation", async () => {
    vi.mocked(produitsApi.lister).mockResolvedValue([PRODUIT_EXEMPLE]);
    vi.mocked(produitsApi.mettreALaCorbeille).mockResolvedValue({
      ...PRODUIT_EXEMPLE,
      supprime_le: "2026-01-02T00:00:00Z",
    });
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const utilisateurEvenement = userEvent.setup();

    render(<ProduitsPage />);
    await screen.findByText("Produit 1");
    await utilisateurEvenement.click(screen.getByText("Supprimer"));

    await waitFor(() => expect(produitsApi.mettreALaCorbeille).toHaveBeenCalledWith("p1"));
    await waitFor(() => expect(screen.queryByText("Produit 1")).not.toBeInTheDocument());
  });

  it("bascule vers la corbeille et restaure un produit", async () => {
    vi.mocked(produitsApi.lister)
      .mockResolvedValueOnce([PRODUIT_EXEMPLE])
      .mockResolvedValueOnce([{ ...PRODUIT_EXEMPLE, supprime_le: "2026-01-02T00:00:00Z" }]);
    vi.mocked(produitsApi.restaurer).mockResolvedValue({ ...PRODUIT_EXEMPLE, supprime_le: null });
    const utilisateurEvenement = userEvent.setup();

    render(<ProduitsPage />);
    await screen.findByText("Produit 1");

    await utilisateurEvenement.click(screen.getByText("Voir la corbeille"));
    await waitFor(() => expect(produitsApi.lister).toHaveBeenCalledWith(true));
    await screen.findByText("Restaurer");

    await utilisateurEvenement.click(screen.getByText("Restaurer"));
    await waitFor(() => expect(produitsApi.restaurer).toHaveBeenCalledWith("p1"));
    await waitFor(() => expect(screen.queryByText("Produit 1")).not.toBeInTheDocument());
  });
});
