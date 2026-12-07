import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { arretsApi } from "../api/arrets";
import { clientsApi } from "../api/clients";
import { declarationsPerteApi } from "../api/declarationsPerte";
import { incidentsApi } from "../api/incidents";
import { lieuxApi } from "../api/lieux";
import { produitsApi } from "../api/produits";
import { tachesApi } from "../api/taches";
import { trajetsApi } from "../api/trajets";
import type {
  Arret,
  Client,
  DeclarationPerteLecture,
  IncidentOperationnelLecture,
  Lieu,
  ObservationClient,
  ObservationLieu,
  Produit,
  Tache,
  Trajet,
  TrajetAValiderLecture,
} from "../api/types";
import { AValiderPage } from "./AValiderPage";

vi.mock("../api/taches", () => ({ tachesApi: { lister: vi.fn() } }));
vi.mock("../api/trajets", () => ({ trajetsApi: { lister: vi.fn(), aValider: vi.fn() } }));
vi.mock("../api/arrets", () => ({ arretsApi: { lister: vi.fn() } }));
vi.mock("../api/lieux", () => ({
  lieuxApi: { lister: vi.fn(), validerObservation: vi.fn(), rejeterObservation: vi.fn() },
}));
vi.mock("../api/produits", () => ({ produitsApi: { lister: vi.fn() } }));
vi.mock("../api/clients", () => ({
  clientsApi: { lister: vi.fn(), validerObservation: vi.fn(), rejeterObservation: vi.fn() },
}));
vi.mock("../api/incidents", () => ({ incidentsApi: { valider: vi.fn(), rejeter: vi.fn() } }));
vi.mock("../api/declarationsPerte", () => ({
  declarationsPerteApi: { valider: vi.fn(), rejeter: vi.fn() },
}));

// Le scan QR lui-même (webcam, décodage) est testé isolément dans `ScannerQr.test.tsx` — ici on
// vérifie seulement que le texte décodé rebranche sur la même logique de sélection de trajet que
// la sélection manuelle, via un composant simulateur minimal.
vi.mock("../components/ScannerQr", () => ({
  ScannerQr: ({ onScan }: { onScan: (texte: string) => void }) => (
    <button type="button" onClick={() => onScan("tr1")}>
      Simuler un scan
    </button>
  ),
}));

const TACHE_EXEMPLE: Tache = {
  id: "t1",
  trajet_id: "tr1",
  type_tache: "depot",
  rang: 0,
  camion_id: "c1",
  arret_id: "a1",
  bloc_ids: [],
  execute_par_id: null,
  debute_le: null,
  termine_le: null,
  supprime_le: null,
  cree_le: "2026-09-01T00:00:00Z",
  modifie_le: "2026-09-01T00:00:00Z",
  avertissements_stock: [],
  avertissements_ressources: [],
  cout_horaire_execution_eur: null,
  cout_camion_par_km_eur: null,
  cout_camion_fixe_journalier_eur: null,
};

const TRAJET_EXEMPLE: Trajet = {
  id: "tr1",
  mission_id: "m1",
  nom: "Trajet Nord",
  distance_km: 10,
  supprime_le: null,
  cree_le: "2026-09-01T00:00:00Z",
  modifie_le: "2026-09-01T00:00:00Z",
  valeur_totale_eur: 0,
  marge_totale_eur: null,
};

const ARRET_EXEMPLE: Arret = {
  id: "a1",
  trajet_id: "tr1",
  libelle: "Client Dupont",
  rang: 0,
  lieu_id: "l1",
  supprime_le: null,
  cree_le: "2026-09-01T00:00:00Z",
  modifie_le: "2026-09-01T00:00:00Z",
};

const LIEU_EXEMPLE: Lieu = {
  id: "l1",
  nom: "Entrepôt Nord",
  adresse: null,
  latitude: null,
  longitude: null,
  client_id: null,
  hauteur_quai_cm: null,
  horaire_livraison_debut: null,
  horaire_livraison_fin: null,
  tonnage_max_kg: null,
  gabarit_max_hauteur_cm: null,
  gabarit_max_largeur_cm: null,
  type_restriction_circulation: null,
  zone_faible_emission: null,
  supprime_le: null,
  cree_le: "2026-09-01T00:00:00Z",
  modifie_le: "2026-09-01T00:00:00Z",
};

const PRODUIT_EXEMPLE: Produit = {
  id: "p1",
  nom: "Assiette",
  poids_unitaire_kg: 0.5,
  longueur_cm: 20,
  largeur_cm: 20,
  hauteur_cm: 2,
  stock_total: 100,
  prix_achat_unitaire_eur: 1,
  prix_vente_unitaire_eur: 2,
  supprime_le: null,
  cree_le: "2026-09-01T00:00:00Z",
  modifie_le: "2026-09-01T00:00:00Z",
};

const CLIENT_EXEMPLE: Client = {
  id: "cl1",
  nom: "Client Dupont",
  contact_nom: null,
  contact_telephone: null,
  delai_paiement_jours: null,
  remise_pourcentage: null,
  tarif_negocie_note: null,
  statut_relation: null,
  supprime_le: null,
  cree_le: "2026-09-01T00:00:00Z",
  modifie_le: "2026-09-01T00:00:00Z",
};

const OBS_CLIENT_EXEMPLE: ObservationClient = {
  id: "oc1",
  client_id: "cl1",
  categorie: "qualite",
  score: 4,
  constate_le: "2026-09-20",
  texte: "Client satisfait de la livraison",
  mission_id: null,
  tache_id: "t1",
  employe_id: null,
  cree_par_id: "u1u1u1u1-0000-0000-0000-000000000000",
  cree_le: "2026-09-20T10:00:00Z",
  statut: "declaree",
  valide_par_id: null,
  valide_le: null,
  commentaire_rejet: null,
};

const OBS_LIEU_EXEMPLE: ObservationLieu = {
  id: "ol1",
  lieu_id: "l1",
  categorie: "defaut",
  constate_le: "2026-09-20",
  texte: "Quai difficile d'accès",
  mission_id: null,
  tache_id: "t1",
  cree_par_id: "u1u1u1u1-0000-0000-0000-000000000000",
  cree_le: "2026-09-20T10:00:00Z",
  statut: "declaree",
  valide_par_id: null,
  valide_le: null,
  commentaire_rejet: null,
};

const INCIDENT_EXEMPLE: IncidentOperationnelLecture = {
  id: "i1",
  categorie: "retard",
  constate_le: "2026-09-20T09:00:00Z",
  texte: "Retard de 30 minutes",
  cout_estime_eur: null,
  mission_id: null,
  trajet_id: "tr1",
  tache_id: null,
  camion_id: null,
  bloc_id: null,
  supprime_le: null,
  cree_par_id: "u1u1u1u1-0000-0000-0000-000000000000",
  cree_le: "2026-09-20T09:00:00Z",
  statut: "declaree",
  valide_par_id: null,
  valide_le: null,
  commentaire_rejet: null,
};

const DECLARATION_EXEMPLE: DeclarationPerteLecture = {
  id: "d1",
  entreprise_id: "e1",
  tache_id: "t1",
  lignes: [{ produit_id: "p1", quantite_perdue: 3, prix_achat_unitaire_eur_au_moment: null }],
  statut: "declaree",
  declare_par_id: "u1u1u1u1-0000-0000-0000-000000000000",
  declare_le: "2026-09-20T10:00:00Z",
  valide_par_id: null,
  valide_le: null,
  commentaire_rejet: null,
  cout_total_eur: null,
};

const A_VALIDER_EXEMPLE: TrajetAValiderLecture = {
  observations_client: [OBS_CLIENT_EXEMPLE],
  observations_lieu: [OBS_LIEU_EXEMPLE],
  incidents: [INCIDENT_EXEMPLE],
  declarations_perte: [DECLARATION_EXEMPLE],
};

function mockerRessources(): void {
  vi.mocked(tachesApi.lister).mockResolvedValue([TACHE_EXEMPLE]);
  vi.mocked(trajetsApi.lister).mockResolvedValue([TRAJET_EXEMPLE]);
  vi.mocked(arretsApi.lister).mockResolvedValue([ARRET_EXEMPLE]);
  vi.mocked(lieuxApi.lister).mockResolvedValue([LIEU_EXEMPLE]);
  vi.mocked(produitsApi.lister).mockResolvedValue([PRODUIT_EXEMPLE]);
  vi.mocked(clientsApi.lister).mockResolvedValue([CLIENT_EXEMPLE]);
}

beforeEach(() => {
  vi.clearAllMocks();
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("AValiderPage", () => {
  it("charge et affiche les quatre listes agrégées après sélection manuelle du trajet", async () => {
    mockerRessources();
    vi.mocked(trajetsApi.aValider).mockResolvedValue(A_VALIDER_EXEMPLE);
    const utilisateurEvenement = userEvent.setup();

    render(<AValiderPage />);

    await utilisateurEvenement.selectOptions(await screen.findByLabelText("Trajet"), "tr1");

    await waitFor(() => expect(trajetsApi.aValider).toHaveBeenCalledWith("tr1"));
    expect(await screen.findByText("Client satisfait de la livraison")).toBeInTheDocument();
    expect(screen.getByText("Quai difficile d'accès")).toBeInTheDocument();
    expect(screen.getByText("Retard de 30 minutes")).toBeInTheDocument();
    expect(screen.getByText("Assiette ×3")).toBeInTheDocument();
  });

  it("le scan QR simulé déclenche la même sélection de trajet que la sélection manuelle", async () => {
    mockerRessources();
    vi.mocked(trajetsApi.aValider).mockResolvedValue(A_VALIDER_EXEMPLE);
    const utilisateurEvenement = userEvent.setup();

    render(<AValiderPage />);
    await screen.findByLabelText("Trajet");

    await utilisateurEvenement.click(screen.getByText("Scanner un QR de trajet"));
    await utilisateurEvenement.click(screen.getByText("Simuler un scan"));

    await waitFor(() => expect(trajetsApi.aValider).toHaveBeenCalledWith("tr1"));
    expect(await screen.findByText("Client satisfait de la livraison")).toBeInTheDocument();
  });

  it("valide une observation client et la retire de la liste", async () => {
    mockerRessources();
    vi.mocked(trajetsApi.aValider).mockResolvedValue(A_VALIDER_EXEMPLE);
    vi.mocked(clientsApi.validerObservation).mockResolvedValue({ ...OBS_CLIENT_EXEMPLE, statut: "validee" });
    const utilisateurEvenement = userEvent.setup();

    render(<AValiderPage />);
    await utilisateurEvenement.selectOptions(await screen.findByLabelText("Trajet"), "tr1");
    await screen.findByText("Client satisfait de la livraison");

    await utilisateurEvenement.click(screen.getAllByText("Valider")[0]);

    await waitFor(() => expect(clientsApi.validerObservation).toHaveBeenCalledWith("cl1", "oc1"));
    expect(screen.queryByText("Client satisfait de la livraison")).not.toBeInTheDocument();
    expect(await screen.findByText("Aucune observation client à valider.")).toBeInTheDocument();
  });

  it("demande un commentaire puis rejette un incident", async () => {
    mockerRessources();
    vi.mocked(trajetsApi.aValider).mockResolvedValue(A_VALIDER_EXEMPLE);
    vi.mocked(incidentsApi.rejeter).mockResolvedValue({
      ...INCIDENT_EXEMPLE,
      statut: "rejetee",
      commentaire_rejet: "Faux positif",
    });
    vi.spyOn(window, "prompt").mockReturnValue("Faux positif");
    const utilisateurEvenement = userEvent.setup();

    render(<AValiderPage />);
    await utilisateurEvenement.selectOptions(await screen.findByLabelText("Trajet"), "tr1");
    await screen.findByText("Retard de 30 minutes");

    const ligneIncident = screen.getByText("Retard de 30 minutes").closest("tr");
    expect(ligneIncident).not.toBeNull();
    const boutonRejeter = ligneIncident!.querySelector("button:last-child") as HTMLButtonElement;
    await utilisateurEvenement.click(boutonRejeter);

    await waitFor(() => expect(incidentsApi.rejeter).toHaveBeenCalledWith("i1", "Faux positif"));
    expect(screen.queryByText("Retard de 30 minutes")).not.toBeInTheDocument();
  });

  it("valide une déclaration de perte et la retire de la liste", async () => {
    mockerRessources();
    vi.mocked(trajetsApi.aValider).mockResolvedValue(A_VALIDER_EXEMPLE);
    vi.mocked(declarationsPerteApi.valider).mockResolvedValue({ ...DECLARATION_EXEMPLE, statut: "validee" });
    const utilisateurEvenement = userEvent.setup();

    render(<AValiderPage />);
    await utilisateurEvenement.selectOptions(await screen.findByLabelText("Trajet"), "tr1");
    await screen.findByText("Assiette ×3");

    const ligneDeclaration = screen.getByText("Assiette ×3").closest("tr");
    expect(ligneDeclaration).not.toBeNull();
    const boutonValider = ligneDeclaration!.querySelector("button:first-child") as HTMLButtonElement;
    await utilisateurEvenement.click(boutonValider);

    await waitFor(() => expect(declarationsPerteApi.valider).toHaveBeenCalledWith("d1"));
    expect(screen.queryByText("Assiette ×3")).not.toBeInTheDocument();
  });
});
