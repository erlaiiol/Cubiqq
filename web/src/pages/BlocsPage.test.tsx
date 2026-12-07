import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { blocsApi } from "../api/blocs";
import { camionsApi } from "../api/camions";
import { produitsApi } from "../api/produits";
import { FixationContenu, StatutCamion, StatutBloc, TypeMobilite, type Bloc, type Camion, type Produit } from "../api/types";
import { BlocsPage } from "./BlocsPage";

vi.mock("../api/blocs", () => ({
  blocsApi: {
    lister: vi.fn(),
    creer: vi.fn(),
    modifier: vi.fn(),
    mettreALaCorbeille: vi.fn(),
    restaurer: vi.fn(),
    estimerComposition: vi.fn(),
  },
}));

vi.mock("../api/camions", () => ({
  camionsApi: {
    lister: vi.fn(),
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

const CAMION_EXEMPLE: Camion = {
  id: "cam1",
  nom: "Camion 1",
  longueur_int_cm: 600,
  largeur_int_cm: 240,
  hauteur_int_cm: 260,
  largeur_porte_cm: 230,
  hauteur_porte_cm: 250,
  poids_max_kg: 3500,
  statut: StatutCamion.EN_SERVICE,
  contraintes: [],
  contraintes_essieux: [],
  essieux: [],
  volume_utile_m3: null,
  cout_par_km_eur: null,
  cout_fixe_journalier_eur: null,
  cree_le: "2026-01-01T00:00:00Z",
  modifie_le: "2026-01-01T00:00:00Z",
};

const BLOC_EXEMPLE: Bloc = {
  id: "bl1",
  identifiant: "Bloc 1",
  type_mobilite: TypeMobilite.CHARIOT_4_ROUES,
  longueur_cm: 100,
  largeur_cm: 80,
  hauteur_cm: 60,
  poids_kg: 20,
  destination: "Client A",
  orientation_autorisee: true,
  empilable: false,
  charge_max_supportee_kg: null,
  fixation_contenu: FixationContenu.STABLE_SANS_FIXATION,
  contraintes: [],
  volume_m3: null,
  composition: [
    {
      produit_id: "prod1",
      quantite: 3,
      prix_achat_unitaire_eur_au_moment: 5,
      prix_vente_unitaire_eur_au_moment: 9,
    },
  ],
  camion_id: null,
  lieu_id: null,
  statut: StatutBloc.A_LA_MAISON,
  valeur_totale_eur: 27,
  supprime_le: null,
  cree_le: "2026-01-01T00:00:00Z",
  modifie_le: "2026-01-01T00:00:00Z",
};

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(produitsApi.lister).mockResolvedValue([PRODUIT_EXEMPLE]);
  vi.mocked(camionsApi.lister).mockResolvedValue([CAMION_EXEMPLE]);
});

describe("BlocsPage", () => {
  it("affiche les blocs chargés avec leur composition", async () => {
    vi.mocked(blocsApi.lister).mockResolvedValue([BLOC_EXEMPLE]);
    render(<BlocsPage />);
    expect(await screen.findByText("Bloc 1")).toBeInTheDocument();
    expect(screen.getByText("Produit 1 ×3")).toBeInTheDocument();
  });

  it("affiche un message quand la liste est vide", async () => {
    vi.mocked(blocsApi.lister).mockResolvedValue([]);
    render(<BlocsPage />);
    expect(await screen.findByText("Aucun bloc pour l'instant.")).toBeInTheDocument();
  });

  it("crée un bloc via le formulaire d'ajout", async () => {
    vi.mocked(blocsApi.lister).mockResolvedValue([]);
    vi.mocked(blocsApi.creer).mockResolvedValue({ ...BLOC_EXEMPLE, id: "bl2", identifiant: "Bloc 2", composition: [] });
    const utilisateurEvenement = userEvent.setup();

    render(<BlocsPage />);
    await screen.findByText("Aucun bloc pour l'instant.");

    await utilisateurEvenement.click(screen.getByText("Nouveau bloc"));
    await utilisateurEvenement.type(screen.getByLabelText("Identifiant"), "Bloc 2");
    await utilisateurEvenement.type(screen.getByLabelText("Destination"), "Client B");
    await utilisateurEvenement.click(screen.getByText("Enregistrer"));

    await waitFor(() => expect(blocsApi.creer).toHaveBeenCalled());
    expect(await screen.findByText("Bloc 2")).toBeInTheDocument();
  });

  it("estime la composition et applique dimensions/poids retournés", async () => {
    vi.mocked(blocsApi.lister).mockResolvedValue([BLOC_EXEMPLE]);
    vi.mocked(blocsApi.estimerComposition).mockResolvedValue({
      longueur_cm: 111,
      largeur_cm: 82,
      hauteur_cm: 63,
      poids_kg: 25,
      allocations: [],
      avertissements: ["Stock de boîtes insuffisant : test."],
    });
    const utilisateurEvenement = userEvent.setup();

    render(<BlocsPage />);
    await screen.findByText("Bloc 1");
    await utilisateurEvenement.click(screen.getByText("Modifier"));
    await utilisateurEvenement.click(screen.getByText("Estimer"));

    await waitFor(() =>
      expect(blocsApi.estimerComposition).toHaveBeenCalledWith(BLOC_EXEMPLE.composition, "bl1"),
    );
    expect(await screen.findByText("Stock de boîtes insuffisant : test.")).toBeInTheDocument();
    expect(screen.getByLabelText("Longueur (cm)")).toHaveValue(111);
  });

  it("met un bloc à la corbeille après confirmation", async () => {
    vi.mocked(blocsApi.lister).mockResolvedValue([BLOC_EXEMPLE]);
    vi.mocked(blocsApi.mettreALaCorbeille).mockResolvedValue({
      ...BLOC_EXEMPLE,
      supprime_le: "2026-01-02T00:00:00Z",
    });
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const utilisateurEvenement = userEvent.setup();

    render(<BlocsPage />);
    await screen.findByText("Bloc 1");
    await utilisateurEvenement.click(screen.getByText("Supprimer"));

    await waitFor(() => expect(blocsApi.mettreALaCorbeille).toHaveBeenCalledWith("bl1"));
    await waitFor(() => expect(screen.queryByText("Bloc 1")).not.toBeInTheDocument());
  });
});
