import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { clientsApi } from "../api/clients";
import { lieuxApi } from "../api/lieux";
import type { Client, Lieu, ObservationLieu } from "../api/types";
import { LieuxPage } from "./LieuxPage";

vi.mock("../api/lieux", () => ({
  lieuxApi: {
    lister: vi.fn(),
    creer: vi.fn(),
    modifier: vi.fn(),
    mettreALaCorbeille: vi.fn(),
    restaurer: vi.fn(),
    listerObservations: vi.fn(),
    creerObservation: vi.fn(),
  },
}));

vi.mock("../api/clients", () => ({
  clientsApi: {
    lister: vi.fn(),
  },
}));

const CLIENT_EXEMPLE: Client = {
  id: "cl1",
  nom: "Client 1",
  contact_nom: null,
  contact_telephone: null,
  delai_paiement_jours: null,
  remise_pourcentage: null,
  tarif_negocie_note: null,
  statut_relation: null,
  supprime_le: null,
  cree_le: "2026-01-01T00:00:00Z",
  modifie_le: "2026-01-01T00:00:00Z",
};

const LIEU_EXEMPLE: Lieu = {
  id: "li1",
  nom: "Lieu 1",
  adresse: "1 rue de Paris",
  latitude: null,
  longitude: null,
  client_id: null,
  hauteur_quai_cm: 120,
  horaire_livraison_debut: "08:00",
  horaire_livraison_fin: "18:00",
  tonnage_max_kg: null,
  gabarit_max_hauteur_cm: null,
  gabarit_max_largeur_cm: null,
  type_restriction_circulation: null,
  zone_faible_emission: null,
  supprime_le: null,
  cree_le: "2026-01-01T00:00:00Z",
  modifie_le: "2026-01-01T00:00:00Z",
};

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(clientsApi.lister).mockResolvedValue([CLIENT_EXEMPLE]);
  vi.mocked(lieuxApi.listerObservations).mockResolvedValue([]);
});

describe("LieuxPage", () => {
  it("affiche les lieux chargés", async () => {
    vi.mocked(lieuxApi.lister).mockResolvedValue([LIEU_EXEMPLE]);
    render(<LieuxPage />);
    expect(await screen.findByText("Lieu 1")).toBeInTheDocument();
  });

  it("affiche un message quand la liste est vide", async () => {
    vi.mocked(lieuxApi.lister).mockResolvedValue([]);
    render(<LieuxPage />);
    expect(await screen.findByText("Aucun lieu pour l'instant.")).toBeInTheDocument();
  });

  it("crée un lieu via le formulaire d'ajout", async () => {
    vi.mocked(lieuxApi.lister).mockResolvedValue([]);
    vi.mocked(lieuxApi.creer).mockResolvedValue({ ...LIEU_EXEMPLE, id: "li2", nom: "Lieu 2" });
    const utilisateurEvenement = userEvent.setup();

    render(<LieuxPage />);
    await screen.findByText("Aucun lieu pour l'instant.");

    await utilisateurEvenement.click(screen.getByText("Nouveau lieu"));
    await utilisateurEvenement.type(screen.getByLabelText("Nom"), "Lieu 2");
    await utilisateurEvenement.click(screen.getByText("Enregistrer"));

    await waitFor(() => expect(lieuxApi.creer).toHaveBeenCalled());
    expect(await screen.findByText("Lieu 2")).toBeInTheDocument();
  });

  it("modifie un lieu existant", async () => {
    vi.mocked(lieuxApi.lister).mockResolvedValue([LIEU_EXEMPLE]);
    vi.mocked(lieuxApi.modifier).mockResolvedValue({ ...LIEU_EXEMPLE, nom: "Lieu modifié" });
    const utilisateurEvenement = userEvent.setup();

    render(<LieuxPage />);
    await screen.findByText("Lieu 1");

    await utilisateurEvenement.click(screen.getByText("Modifier"));
    fireEvent.change(screen.getByLabelText("Nom"), { target: { value: "Lieu modifié" } });
    await utilisateurEvenement.click(screen.getByText("Enregistrer"));

    await waitFor(() =>
      expect(lieuxApi.modifier).toHaveBeenCalledWith("li1", expect.objectContaining({ nom: "Lieu modifié" })),
    );
    expect(await screen.findByText("Lieu modifié")).toBeInTheDocument();
  });

  it("met un lieu à la corbeille après confirmation", async () => {
    vi.mocked(lieuxApi.lister).mockResolvedValue([LIEU_EXEMPLE]);
    vi.mocked(lieuxApi.mettreALaCorbeille).mockResolvedValue({
      ...LIEU_EXEMPLE,
      supprime_le: "2026-01-02T00:00:00Z",
    });
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const utilisateurEvenement = userEvent.setup();

    render(<LieuxPage />);
    await screen.findByText("Lieu 1");
    await utilisateurEvenement.click(screen.getByText("Supprimer"));

    await waitFor(() => expect(lieuxApi.mettreALaCorbeille).toHaveBeenCalledWith("li1"));
    await waitFor(() => expect(screen.queryByText("Lieu 1")).not.toBeInTheDocument());
  });

  it("ouvre le panneau d'observations et en ajoute une", async () => {
    vi.mocked(lieuxApi.lister).mockResolvedValue([LIEU_EXEMPLE]);
    const observation: ObservationLieu = {
      id: "obsL1",
      lieu_id: "li1",
      categorie: "defaut",
      constate_le: "2026-01-05",
      texte: "Quai encombré",
      mission_id: null,
      tache_id: null,
      cree_par_id: "u1",
      cree_le: "2026-01-05T00:00:00Z",
      statut: "validee",
      valide_par_id: null,
      valide_le: null,
      commentaire_rejet: null,
    };
    vi.mocked(lieuxApi.creerObservation).mockResolvedValue(observation);
    const utilisateurEvenement = userEvent.setup();

    render(<LieuxPage />);
    await screen.findByText("Lieu 1");
    await utilisateurEvenement.click(screen.getByText("Observations"));
    await screen.findByText("Aucune observation pour l'instant.");

    await utilisateurEvenement.type(screen.getByLabelText("Texte de l'observation"), "Quai encombré");
    await utilisateurEvenement.click(screen.getByText("Ajouter"));

    await waitFor(() => expect(lieuxApi.creerObservation).toHaveBeenCalledWith("li1", expect.any(Object)));
    expect(await screen.findByText(/Quai encombré/)).toBeInTheDocument();
  });
});
