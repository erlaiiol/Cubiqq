import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { calculsApi } from "../api/calculs";
import { blocsApi } from "../api/blocs";
import { camionsApi } from "../api/camions";
import { StatutBloc, StatutCamion, TypeMobilite, FixationContenu, type Bloc, type Calcul, type CalculLecture, type Camion } from "../api/types";
import { CalculsPage } from "./CalculsPage";

vi.mock("../api/calculs", () => ({
  calculsApi: {
    lister: vi.fn(),
    lire: vi.fn(),
    lancer: vi.fn(),
    urlVueDessus: vi.fn(),
    urlVueArriere: vi.fn(),
  },
}));

vi.mock("../api/camions", () => ({
  camionsApi: {
    lister: vi.fn(),
  },
}));

vi.mock("../api/blocs", () => ({
  blocsApi: {
    lister: vi.fn(),
  },
}));

const CAMION_EXEMPLE: Camion = {
  id: "c1",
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

const CALCUL_EXEMPLE: Calcul = {
  id: "calc1",
  statut: "succes",
  mission_id: "m1",
  camion_ids: ["c1"],
  bloc_ids: ["b1"],
  cree_le: "2026-09-19T10:00:00Z",
};

const CALCUL_DETAIL: CalculLecture = {
  ...CALCUL_EXEMPLE,
  marge_cm: 2,
  marge_volume_ratio: 0.95,
  resultat: {
    affectation: { b1: "c1" },
    blocs_non_affectes: [],
    camions_utilises: ["c1"],
    alertes_affectation: [],
    plans: {
      c1: {
        faisable: true,
        ordre_chargement: ["b1"],
        couleurs: { b1: "#ff0000" },
        alertes: [],
        avertissements: [],
        etapes: [{ libelle: "Départ dépôt", arret_id: null, blocs_a_bord: ["b1"] }],
      },
    },
  },
};

const BLOC_EXEMPLE: Bloc = {
  id: "b1",
  identifiant: "BLOC-001",
  type_mobilite: TypeMobilite.PALETTE,
  longueur_cm: 120,
  largeur_cm: 80,
  hauteur_cm: 100,
  poids_kg: 200,
  destination: "Client A",
  orientation_autorisee: true,
  empilable: true,
  charge_max_supportee_kg: null,
  fixation_contenu: FixationContenu.STABLE_SANS_FIXATION,
  contraintes: [],
  volume_m3: null,
  composition: [],
  camion_id: null,
  lieu_id: null,
  statut: StatutBloc.A_LA_MAISON,
  valeur_totale_eur: 0,
  supprime_le: null,
  cree_le: "2026-01-01T00:00:00Z",
  modifie_le: "2026-01-01T00:00:00Z",
};

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(camionsApi.lister).mockResolvedValue([CAMION_EXEMPLE]);
  vi.mocked(blocsApi.lister).mockResolvedValue([BLOC_EXEMPLE]);
  vi.mocked(calculsApi.urlVueDessus).mockResolvedValue("blob:vue-dessus");
  vi.mocked(calculsApi.urlVueArriere).mockResolvedValue("blob:vue-arriere");
});

describe("CalculsPage", () => {
  it("affiche la liste des calculs", async () => {
    vi.mocked(calculsApi.lister).mockResolvedValue([CALCUL_EXEMPLE]);
    render(<CalculsPage />);
    expect(await screen.findByText("succes")).toBeInTheDocument();
    expect(screen.getByText("Mission")).toBeInTheDocument();
  });

  it("affiche un message quand il n'y a aucun calcul", async () => {
    vi.mocked(calculsApi.lister).mockResolvedValue([]);
    render(<CalculsPage />);
    expect(await screen.findByText("Aucun calcul pour l'instant.")).toBeInTheDocument();
  });

  it("affiche le plan d'un calcul sélectionné", async () => {
    vi.mocked(calculsApi.lister).mockResolvedValue([CALCUL_EXEMPLE]);
    vi.mocked(calculsApi.lire).mockResolvedValue(CALCUL_DETAIL);
    const utilisateurEvenement = userEvent.setup();

    render(<CalculsPage />);
    await screen.findByText("succes");
    await utilisateurEvenement.click(screen.getByText("Voir le plan"));

    expect(await screen.findByText("Camion 1")).toBeInTheDocument();
    expect(await screen.findByAltText("Vue de dessus — Camion 1")).toBeInTheDocument();
    expect(await screen.findByAltText("Vue arrière — Camion 1")).toBeInTheDocument();
    expect(screen.getByLabelText("Étape affichée pour Camion 1")).toBeInTheDocument();
  });

  it("lance un calcul ad hoc et sélectionne le résultat", async () => {
    vi.mocked(calculsApi.lister).mockResolvedValue([]);
    const calculLance: Calcul = { ...CALCUL_EXEMPLE, id: "calc2", mission_id: null };
    vi.mocked(calculsApi.lancer).mockResolvedValue(calculLance);
    vi.mocked(calculsApi.lire).mockResolvedValue({ ...CALCUL_DETAIL, id: "calc2", mission_id: null });
    const utilisateurEvenement = userEvent.setup();

    render(<CalculsPage />);
    await screen.findByText("Aucun calcul pour l'instant.");

    await utilisateurEvenement.click(screen.getByText("Nouveau calcul (ad hoc)"));
    await utilisateurEvenement.click(screen.getByRole("checkbox", { name: "Camion 1" }));
    await utilisateurEvenement.click(screen.getByRole("checkbox", { name: /BLOC-001/ }));
    await utilisateurEvenement.click(screen.getByRole("button", { name: "Lancer le calcul" }));

    await waitFor(() => expect(calculsApi.lancer).toHaveBeenCalledWith(["c1"], ["b1"]));
    expect(await screen.findByText("Camion 1", { selector: "h4" })).toBeInTheDocument();
  });
});
