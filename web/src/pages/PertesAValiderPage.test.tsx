import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { arretsApi } from "../api/arrets";
import { declarationsPerteApi } from "../api/declarationsPerte";
import { lieuxApi } from "../api/lieux";
import { produitsApi } from "../api/produits";
import { tachesApi } from "../api/taches";
import { trajetsApi } from "../api/trajets";
import type { Arret, DeclarationPerteLecture, Lieu, Produit, Tache, Trajet } from "../api/types";
import { PertesAValiderPage } from "./PertesAValiderPage";

vi.mock("../api/declarationsPerte", () => ({
  declarationsPerteApi: {
    lister: vi.fn(),
    lire: vi.fn(),
    valider: vi.fn(),
    rejeter: vi.fn(),
  },
}));

vi.mock("../api/taches", () => ({
  tachesApi: {
    lister: vi.fn(),
  },
}));

vi.mock("../api/trajets", () => ({
  trajetsApi: {
    lister: vi.fn(),
  },
}));

vi.mock("../api/arrets", () => ({
  arretsApi: {
    lister: vi.fn(),
  },
}));

vi.mock("../api/lieux", () => ({
  lieuxApi: {
    lister: vi.fn(),
  },
}));

vi.mock("../api/produits", () => ({
  produitsApi: {
    lister: vi.fn(),
  },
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

function mockerRessources(): void {
  vi.mocked(tachesApi.lister).mockResolvedValue([TACHE_EXEMPLE]);
  vi.mocked(trajetsApi.lister).mockResolvedValue([TRAJET_EXEMPLE]);
  vi.mocked(arretsApi.lister).mockResolvedValue([ARRET_EXEMPLE]);
  vi.mocked(lieuxApi.lister).mockResolvedValue([LIEU_EXEMPLE]);
  vi.mocked(produitsApi.lister).mockResolvedValue([PRODUIT_EXEMPLE]);
}

beforeEach(() => {
  vi.clearAllMocks();
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("PertesAValiderPage", () => {
  it("affiche les déclarations avec leur contexte résolu", async () => {
    mockerRessources();
    vi.mocked(declarationsPerteApi.lister).mockResolvedValue([DECLARATION_EXEMPLE]);

    render(<PertesAValiderPage />);

    expect(
      await screen.findByText("Dépôt — trajet Trajet Nord — arrêt Client Dupont (Entrepôt Nord)"),
    ).toBeInTheDocument();
    expect(screen.getByText("Assiette ×3")).toBeInTheDocument();
    expect(declarationsPerteApi.lister).toHaveBeenCalledWith("declaree");
  });

  it("affiche un message quand la liste est vide", async () => {
    mockerRessources();
    vi.mocked(declarationsPerteApi.lister).mockResolvedValue([]);

    render(<PertesAValiderPage />);

    expect(await screen.findByText("Aucune perte à valider pour le moment.")).toBeInTheDocument();
  });

  it("valide une déclaration et retire la ligne de la liste", async () => {
    mockerRessources();
    vi.mocked(declarationsPerteApi.lister).mockResolvedValue([DECLARATION_EXEMPLE]);
    vi.mocked(declarationsPerteApi.valider).mockResolvedValue({
      ...DECLARATION_EXEMPLE,
      statut: "validee",
    });
    const utilisateurEvenement = userEvent.setup();

    render(<PertesAValiderPage />);
    await screen.findByText("Assiette ×3");

    await utilisateurEvenement.click(screen.getByText("Valider"));

    await waitFor(() => expect(declarationsPerteApi.valider).toHaveBeenCalledWith("d1"));
    expect(await screen.findByText("Aucune perte à valider pour le moment.")).toBeInTheDocument();
  });

  it("demande un commentaire puis rejette la déclaration", async () => {
    mockerRessources();
    vi.mocked(declarationsPerteApi.lister).mockResolvedValue([DECLARATION_EXEMPLE]);
    vi.mocked(declarationsPerteApi.rejeter).mockResolvedValue({
      ...DECLARATION_EXEMPLE,
      statut: "rejetee",
      commentaire_rejet: "Casse transport",
    });
    vi.spyOn(window, "prompt").mockReturnValue("Casse transport");
    const utilisateurEvenement = userEvent.setup();

    render(<PertesAValiderPage />);
    await screen.findByText("Assiette ×3");

    await utilisateurEvenement.click(screen.getByText("Rejeter"));

    await waitFor(() =>
      expect(declarationsPerteApi.rejeter).toHaveBeenCalledWith("d1", "Casse transport"),
    );
    expect(await screen.findByText("Aucune perte à valider pour le moment.")).toBeInTheDocument();
  });

  it("n'appelle pas l'API de rejet si l'utilisateur annule le commentaire", async () => {
    mockerRessources();
    vi.mocked(declarationsPerteApi.lister).mockResolvedValue([DECLARATION_EXEMPLE]);
    vi.spyOn(window, "prompt").mockReturnValue(null);
    const utilisateurEvenement = userEvent.setup();

    render(<PertesAValiderPage />);
    await screen.findByText("Assiette ×3");

    await utilisateurEvenement.click(screen.getByText("Rejeter"));

    await waitFor(() => expect(window.prompt).toHaveBeenCalled());
    expect(declarationsPerteApi.rejeter).not.toHaveBeenCalled();
  });
});
