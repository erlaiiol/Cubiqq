import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { arretsApi } from "../api/arrets";
import { blocsApi } from "../api/blocs";
import { camionsApi } from "../api/camions";
import { employesApi } from "../api/employes";
import { journeesApi } from "../api/journees";
import { lieuxApi } from "../api/lieux";
import { missionsApi } from "../api/missions";
import { tachesApi } from "../api/taches";
import { trajetsApi } from "../api/trajets";
import {
  FixationContenu,
  StatutBloc,
  StatutCamion,
  StatutMission,
  TypeMobilite,
  type Bloc,
  type Camion,
  type Employe,
  type Journee,
  type Mission,
  type Trajet,
} from "../api/types";
import { MissionsPage } from "./MissionsPage";

vi.mock("../api/missions", () => ({
  missionsApi: {
    lister: vi.fn(),
    creer: vi.fn(),
    modifier: vi.fn(),
    mettreALaCorbeille: vi.fn(),
    restaurer: vi.fn(),
    demarrer: vi.fn(),
    cloturer: vi.fn(),
    planifier: vi.fn(),
  },
}));
vi.mock("../api/journees", () => ({ journeesApi: { lister: vi.fn() } }));
vi.mock("../api/employes", () => ({ employesApi: { lister: vi.fn() } }));
vi.mock("../api/camions", () => ({ camionsApi: { lister: vi.fn() } }));
vi.mock("../api/blocs", () => ({ blocsApi: { lister: vi.fn() } }));
vi.mock("../api/lieux", () => ({ lieuxApi: { lister: vi.fn() } }));
vi.mock("../api/trajets", () => ({
  trajetsApi: {
    lister: vi.fn(),
    creer: vi.fn(),
    modifier: vi.fn(),
    mettreALaCorbeille: vi.fn(),
    listerFrais: vi.fn(),
    creerFrais: vi.fn(),
    telechargerFichePdf: vi.fn(),
  },
}));
vi.mock("../api/arrets", () => ({
  arretsApi: {
    lister: vi.fn(),
    creer: vi.fn(),
    modifier: vi.fn(),
    mettreALaCorbeille: vi.fn(),
    telechargerFicheClientPdf: vi.fn(),
  },
}));
vi.mock("../api/taches", () => ({
  tachesApi: { lister: vi.fn(), creer: vi.fn(), modifier: vi.fn(), mettreALaCorbeille: vi.fn() },
}));

const JOURNEE: Journee = {
  id: "j1",
  date: "2026-12-01",
  supprime_le: null,
  cree_le: "2026-01-01T00:00:00Z",
  modifie_le: "2026-01-01T00:00:00Z",
};

const EMPLOYE: Employe = {
  id: "e1",
  nom: "Alice",
  telephone: null,
  taux_horaire_eur: null,
  supprime_le: null,
  cree_le: "2026-01-01T00:00:00Z",
  modifie_le: "2026-01-01T00:00:00Z",
};

const CAMION: Camion = {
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

const BLOC: Bloc = {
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
  composition: [],
  camion_id: null,
  lieu_id: null,
  statut: StatutBloc.A_LA_MAISON,
  valeur_totale_eur: 0,
  supprime_le: null,
  cree_le: "2026-01-01T00:00:00Z",
  modifie_le: "2026-01-01T00:00:00Z",
};

const MISSION: Mission = {
  id: "m1",
  nom: "Mission 1",
  journee_id: "j1",
  employe_ids: ["e1"],
  statut: StatutMission.PLANIFIEE,
  supprime_le: null,
  cree_le: "2026-01-01T00:00:00Z",
  modifie_le: "2026-01-01T00:00:00Z",
  valeur_totale_eur: 100,
  avertissements_ressources: [],
  marge_totale_eur: 40,
};

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(journeesApi.lister).mockResolvedValue([JOURNEE]);
  vi.mocked(employesApi.lister).mockResolvedValue([EMPLOYE]);
  vi.mocked(camionsApi.lister).mockResolvedValue([CAMION]);
  vi.mocked(blocsApi.lister).mockResolvedValue([BLOC]);
  vi.mocked(lieuxApi.lister).mockResolvedValue([]);
  vi.mocked(trajetsApi.lister).mockResolvedValue([]);
  vi.mocked(arretsApi.lister).mockResolvedValue([]);
  vi.mocked(tachesApi.lister).mockResolvedValue([]);
  vi.mocked(trajetsApi.listerFrais).mockResolvedValue([]);
});

describe("MissionsPage", () => {
  it("affiche les missions chargées avec journée et employés résolus", async () => {
    vi.mocked(missionsApi.lister).mockResolvedValue([MISSION]);
    render(<MissionsPage />);
    expect(await screen.findByText("Mission 1")).toBeInTheDocument();
    expect(screen.getByText("2026-12-01")).toBeInTheDocument();
    expect(screen.getByText("Alice")).toBeInTheDocument();
    expect(screen.getByText("Planifiée")).toBeInTheDocument();
  });

  it("affiche un message quand la liste est vide", async () => {
    vi.mocked(missionsApi.lister).mockResolvedValue([]);
    render(<MissionsPage />);
    expect(await screen.findByText("Aucune mission pour l'instant.")).toBeInTheDocument();
  });

  it("crée une mission via le formulaire d'ajout", async () => {
    vi.mocked(missionsApi.lister).mockResolvedValue([]);
    vi.mocked(missionsApi.creer).mockResolvedValue({ ...MISSION, id: "m2", nom: "Mission 2" });
    const utilisateurEvenement = userEvent.setup();

    render(<MissionsPage />);
    await screen.findByText("Aucune mission pour l'instant.");

    await utilisateurEvenement.click(screen.getByText("Nouvelle mission"));
    // `fireEvent.change` plutôt que `userEvent.type` caractère par caractère : la colonne
    // "Employés" de `colonnesTable` recalcule toute la liste de cases à cocher à chaque frappe
    // (dépendance sur `brouillon`, voir CamionsPage.test.tsx pour le même précédent), ce qui
    // rend la saisie clavier réaliste lente au point de dépasser le timeout par défaut du test.
    fireEvent.change(screen.getByLabelText("Nom"), { target: { value: "Mission 2" } });
    await utilisateurEvenement.click(screen.getByLabelText("Alice"));
    await utilisateurEvenement.click(screen.getByText("Enregistrer"));

    await waitFor(() =>
      expect(missionsApi.creer).toHaveBeenCalledWith(
        expect.objectContaining({ nom: "Mission 2", employe_ids: ["e1"] }),
      ),
    );
    expect(await screen.findByText("Mission 2")).toBeInTheDocument();
  });

  it("démarre une mission planifiée", async () => {
    vi.mocked(missionsApi.lister).mockResolvedValue([MISSION]);
    vi.mocked(missionsApi.demarrer).mockResolvedValue({ ...MISSION, statut: StatutMission.EN_COURS });
    const utilisateurEvenement = userEvent.setup();

    render(<MissionsPage />);
    await screen.findByText("Mission 1");
    await utilisateurEvenement.click(screen.getByText("Démarrer"));

    await waitFor(() => expect(missionsApi.demarrer).toHaveBeenCalledWith("m1"));
    expect(await screen.findByText("En cours")).toBeInTheDocument();
  });

  it("met une mission à la corbeille après confirmation", async () => {
    vi.mocked(missionsApi.lister).mockResolvedValue([MISSION]);
    vi.mocked(missionsApi.mettreALaCorbeille).mockResolvedValue({
      ...MISSION,
      supprime_le: "2026-09-22T00:00:00Z",
    });
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const utilisateurEvenement = userEvent.setup();

    render(<MissionsPage />);
    await screen.findByText("Mission 1");
    await utilisateurEvenement.click(screen.getByText("Supprimer"));

    await waitFor(() => expect(missionsApi.mettreALaCorbeille).toHaveBeenCalledWith("m1"));
    await waitFor(() => expect(screen.queryByText("Mission 1")).not.toBeInTheDocument());
  });

  it("ouvre le panneau de détails et crée un trajet", async () => {
    vi.mocked(missionsApi.lister).mockResolvedValue([MISSION]);
    const trajet: Trajet = {
      id: "t1",
      mission_id: "m1",
      nom: "Trajet 1",
      distance_km: 50,
      supprime_le: null,
      cree_le: "2026-01-01T00:00:00Z",
      modifie_le: "2026-01-01T00:00:00Z",
      valeur_totale_eur: 0,
      marge_totale_eur: 0,
    };
    vi.mocked(trajetsApi.creer).mockResolvedValue(trajet);
    const utilisateurEvenement = userEvent.setup();

    render(<MissionsPage />);
    await screen.findByText("Mission 1");
    await utilisateurEvenement.click(screen.getByText("Détails"));
    await screen.findByText("Aucun trajet pour l'instant.");

    await utilisateurEvenement.click(screen.getByText("+ Trajet"));
    await utilisateurEvenement.type(screen.getByLabelText("Nom du trajet"), "Trajet 1");
    await utilisateurEvenement.click(screen.getByText("Enregistrer"));

    await waitFor(() =>
      expect(trajetsApi.creer).toHaveBeenCalledWith(expect.objectContaining({ nom: "Trajet 1", mission_id: "m1" })),
    );
    expect(await screen.findByText(/Trajet 1/)).toBeInTheDocument();
  });

  it("planifie automatiquement une mission", async () => {
    vi.mocked(missionsApi.lister).mockResolvedValue([MISSION]);
    vi.mocked(missionsApi.planifier).mockResolvedValue({
      id: "calc1",
      statut: "succes",
      mission_id: "m1",
      camion_ids: ["c1"],
      bloc_ids: ["bl1"],
      cree_le: "2026-09-19T00:00:00Z",
    });
    const utilisateurEvenement = userEvent.setup();

    render(<MissionsPage />);
    await screen.findByText("Mission 1");
    await utilisateurEvenement.click(screen.getByText("Détails"));
    await screen.findByText("Planification automatique");

    await utilisateurEvenement.click(screen.getByLabelText("Bloc 1"));
    await utilisateurEvenement.click(screen.getByLabelText("Camion 1"));
    await utilisateurEvenement.type(screen.getByLabelText("Arrêt 1"), "Client A");
    await utilisateurEvenement.click(screen.getByText("Planifier automatiquement"));

    await waitFor(() =>
      expect(missionsApi.planifier).toHaveBeenCalledWith("m1", {
        bloc_ids: ["bl1"],
        camion_ids_disponibles: ["c1"],
        arrets: ["Client A"],
      }),
    );
    expect(await screen.findByText(/Calcul généré/)).toBeInTheDocument();
  });
});
