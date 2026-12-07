import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { clientsApi } from "../api/clients";
import { StatutRelationClient, type Client, type HistoriqueClient, type ObservationClient } from "../api/types";
import { ClientsPage } from "./ClientsPage";

vi.mock("../api/clients", () => ({
  clientsApi: {
    lister: vi.fn(),
    creer: vi.fn(),
    modifier: vi.fn(),
    mettreALaCorbeille: vi.fn(),
    restaurer: vi.fn(),
    ajusterStatutRelation: vi.fn(),
    historique: vi.fn(),
    listerObservations: vi.fn(),
    creerObservation: vi.fn(),
  },
}));

const CLIENT_EXEMPLE: Client = {
  id: "cl1",
  nom: "Client 1",
  contact_nom: "Jean Dupont",
  contact_telephone: "0102030405",
  delai_paiement_jours: 30,
  remise_pourcentage: 5,
  tarif_negocie_note: null,
  statut_relation: null,
  supprime_le: null,
  cree_le: "2026-01-01T00:00:00Z",
  modifie_le: "2026-01-01T00:00:00Z",
};

const HISTORIQUE_EXEMPLE: HistoriqueClient = {
  valeur_totale_eur: 1000,
  nb_livraisons: 4,
  valeur_six_derniers_mois_eur: 600,
  valeur_six_mois_precedents_eur: 400,
  employes_rencontres: [{ employe_id: "e1", employe_nom: "Alice", nb_taches: 3 }],
  marge_totale_eur: 250,
};

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(clientsApi.historique).mockResolvedValue(HISTORIQUE_EXEMPLE);
  vi.mocked(clientsApi.listerObservations).mockResolvedValue([]);
});

describe("ClientsPage", () => {
  it("affiche les clients chargés", async () => {
    vi.mocked(clientsApi.lister).mockResolvedValue([CLIENT_EXEMPLE]);
    render(<ClientsPage />);
    expect(await screen.findByText("Client 1")).toBeInTheDocument();
  });

  it("affiche un message quand la liste est vide", async () => {
    vi.mocked(clientsApi.lister).mockResolvedValue([]);
    render(<ClientsPage />);
    expect(await screen.findByText("Aucun client pour l'instant.")).toBeInTheDocument();
  });

  it("crée un client via le formulaire d'ajout", async () => {
    vi.mocked(clientsApi.lister).mockResolvedValue([]);
    vi.mocked(clientsApi.creer).mockResolvedValue({ ...CLIENT_EXEMPLE, id: "cl2", nom: "Client 2" });
    const utilisateurEvenement = userEvent.setup();

    render(<ClientsPage />);
    await screen.findByText("Aucun client pour l'instant.");

    await utilisateurEvenement.click(screen.getByText("Nouveau client"));
    await utilisateurEvenement.type(screen.getByLabelText("Nom"), "Client 2");
    await utilisateurEvenement.click(screen.getByText("Enregistrer"));

    await waitFor(() => expect(clientsApi.creer).toHaveBeenCalled());
    expect(await screen.findByText("Client 2")).toBeInTheDocument();
  });

  it("modifie un client existant", async () => {
    vi.mocked(clientsApi.lister).mockResolvedValue([CLIENT_EXEMPLE]);
    vi.mocked(clientsApi.modifier).mockResolvedValue({ ...CLIENT_EXEMPLE, nom: "Client modifié" });
    const utilisateurEvenement = userEvent.setup();

    render(<ClientsPage />);
    await screen.findByText("Client 1");

    await utilisateurEvenement.click(screen.getByText("Modifier"));
    fireEvent.change(screen.getByLabelText("Nom"), { target: { value: "Client modifié" } });
    await utilisateurEvenement.click(screen.getByText("Enregistrer"));

    await waitFor(() =>
      expect(clientsApi.modifier).toHaveBeenCalledWith("cl1", expect.objectContaining({ nom: "Client modifié" })),
    );
    expect(await screen.findByText("Client modifié")).toBeInTheDocument();
  });

  it("met un client à la corbeille après confirmation", async () => {
    vi.mocked(clientsApi.lister).mockResolvedValue([CLIENT_EXEMPLE]);
    vi.mocked(clientsApi.mettreALaCorbeille).mockResolvedValue({
      ...CLIENT_EXEMPLE,
      supprime_le: "2026-01-02T00:00:00Z",
    });
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const utilisateurEvenement = userEvent.setup();

    render(<ClientsPage />);
    await screen.findByText("Client 1");
    await utilisateurEvenement.click(screen.getByText("Supprimer"));

    await waitFor(() => expect(clientsApi.mettreALaCorbeille).toHaveBeenCalledWith("cl1"));
    await waitFor(() => expect(screen.queryByText("Client 1")).not.toBeInTheDocument());
  });

  it("ouvre le panneau de détails avec historique et observations", async () => {
    vi.mocked(clientsApi.lister).mockResolvedValue([CLIENT_EXEMPLE]);
    const observation: ObservationClient = {
      id: "obs1",
      client_id: "cl1",
      categorie: "qualite",
      score: 4,
      constate_le: "2026-01-05",
      texte: "Livraison sans souci",
      mission_id: null,
      tache_id: null,
      employe_id: null,
      cree_par_id: "u1",
      cree_le: "2026-01-05T00:00:00Z",
      statut: "validee",
      valide_par_id: null,
      valide_le: null,
      commentaire_rejet: null,
    };
    vi.mocked(clientsApi.listerObservations).mockResolvedValue([observation]);
    const utilisateurEvenement = userEvent.setup();

    render(<ClientsPage />);
    await screen.findByText("Client 1");
    await utilisateurEvenement.click(screen.getByText("Détails"));

    expect(await screen.findByText(/Valeur totale livrée : 1000.00/)).toBeInTheDocument();
    expect(screen.getByText(/Alice/)).toBeInTheDocument();
    expect(screen.getByText(/Livraison sans souci/)).toBeInTheDocument();
  });

  it("ajuste le statut de la relation depuis le panneau de détails", async () => {
    vi.mocked(clientsApi.lister).mockResolvedValue([CLIENT_EXEMPLE]);
    vi.mocked(clientsApi.ajusterStatutRelation).mockResolvedValue({
      ...CLIENT_EXEMPLE,
      statut_relation: StatutRelationClient.BONNE,
    });
    const utilisateurEvenement = userEvent.setup();

    render(<ClientsPage />);
    await screen.findByText("Client 1");
    await utilisateurEvenement.click(screen.getByText("Détails"));
    await screen.findByLabelText("Statut de la relation");

    fireEvent.change(screen.getByLabelText("Statut de la relation"), {
      target: { value: StatutRelationClient.BONNE },
    });

    await waitFor(() =>
      expect(clientsApi.ajusterStatutRelation).toHaveBeenCalledWith("cl1", StatutRelationClient.BONNE),
    );
  });
});
