import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { comptesApi } from "../api/comptes";
import type { CompteProvisionneCreeLecture, CompteProvisionneLecture } from "../api/types";
import { ComptesEquipePage } from "./ComptesEquipePage";

vi.mock("../api/comptes", () => ({
  comptesApi: {
    lister: vi.fn(),
    creer: vi.fn(),
    revoquer: vi.fn(),
    reactiver: vi.fn(),
  },
}));

// La génération réelle du QR code s'appuie sur `<canvas>`, non implémenté par jsdom — mockée
// pour isoler le test du rendu du panneau de secrets, pas de la bibliothèque QR elle-même.
vi.mock("qrcode", () => ({
  default: { toDataURL: vi.fn().mockResolvedValue("data:image/png;base64,fake") },
}));

const COMPTE_EXEMPLE: CompteProvisionneLecture = {
  id: "u1",
  libelle: "Intérimaire quai 3",
  statut: "actif",
  expire_le: "2026-12-01T00:00:00Z",
  revoque_le: null,
  cree_le: "2026-09-01T00:00:00Z",
};

beforeEach(() => {
  vi.clearAllMocks();
});

describe("ComptesEquipePage", () => {
  it("affiche les comptes chargés", async () => {
    vi.mocked(comptesApi.lister).mockResolvedValue([COMPTE_EXEMPLE]);
    render(<ComptesEquipePage />);
    expect(await screen.findByText("Intérimaire quai 3")).toBeInTheDocument();
    expect(screen.getByText("Actif")).toBeInTheDocument();
  });

  it("affiche un message quand la liste est vide", async () => {
    vi.mocked(comptesApi.lister).mockResolvedValue([]);
    render(<ComptesEquipePage />);
    expect(await screen.findByText("Aucun compte provisionné pour le moment.")).toBeInTheDocument();
  });

  it("crée un compte et affiche le panneau de secrets", async () => {
    vi.mocked(comptesApi.lister).mockResolvedValue([]);
    const cree: CompteProvisionneCreeLecture = {
      compte: { ...COMPTE_EXEMPLE, id: "u2" },
      secrets: {
        identifiant: "quai3.a1b2",
        mot_de_passe: "xyz-secret",
        lien_connexion: "cubiqq://lien/abc123",
      },
    };
    vi.mocked(comptesApi.creer).mockResolvedValue(cree);
    const utilisateurEvenement = userEvent.setup();

    render(<ComptesEquipePage />);
    await screen.findByText("Aucun compte provisionné pour le moment.");

    await utilisateurEvenement.click(screen.getByText("Nouveau compte"));
    await utilisateurEvenement.type(screen.getByLabelText("Libellé"), "Intérimaire quai 3");
    await utilisateurEvenement.click(screen.getByText("Créer"));

    await waitFor(() => expect(comptesApi.creer).toHaveBeenCalled());
    expect(await screen.findByText("cubiqq://lien/abc123")).toBeInTheDocument();
    expect(screen.getByText("xyz-secret")).toBeInTheDocument();
    expect(await screen.findByAltText("QR code du lien de connexion")).toBeInTheDocument();
  });

  it("révoque un compte actif", async () => {
    vi.mocked(comptesApi.lister).mockResolvedValue([COMPTE_EXEMPLE]);
    vi.mocked(comptesApi.revoquer).mockResolvedValue(undefined);
    const utilisateurEvenement = userEvent.setup();

    render(<ComptesEquipePage />);
    await screen.findByText("Intérimaire quai 3");
    await utilisateurEvenement.click(screen.getByText("Révoquer"));

    await waitFor(() => expect(comptesApi.revoquer).toHaveBeenCalledWith("u1"));
    expect(await screen.findByText("Révoqué")).toBeInTheDocument();
  });

  it("réactive un compte révoqué", async () => {
    vi.mocked(comptesApi.lister).mockResolvedValue([{ ...COMPTE_EXEMPLE, statut: "revoque" }]);
    vi.mocked(comptesApi.reactiver).mockResolvedValue(undefined);
    const utilisateurEvenement = userEvent.setup();

    render(<ComptesEquipePage />);
    await screen.findByText("Intérimaire quai 3");
    await utilisateurEvenement.click(screen.getByText("Réactiver"));

    await waitFor(() => expect(comptesApi.reactiver).toHaveBeenCalledWith("u1"));
    expect(await screen.findByText("Actif")).toBeInTheDocument();
  });
});
