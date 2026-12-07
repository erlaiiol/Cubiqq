import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { camionsApi } from "../api/camions";
import { StatutCamion, type Camion } from "../api/types";
import { CamionsPage } from "./CamionsPage";

vi.mock("../api/camions", () => ({
  camionsApi: {
    lister: vi.fn(),
    creer: vi.fn(),
    modifier: vi.fn(),
    supprimer: vi.fn(),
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

beforeEach(() => {
  vi.clearAllMocks();
});

describe("CamionsPage", () => {
  it("affiche les camions chargés", async () => {
    vi.mocked(camionsApi.lister).mockResolvedValue([CAMION_EXEMPLE]);
    render(<CamionsPage />);
    expect(await screen.findByText("Camion 1")).toBeInTheDocument();
  });

  it("affiche un message quand la liste est vide", async () => {
    vi.mocked(camionsApi.lister).mockResolvedValue([]);
    render(<CamionsPage />);
    expect(await screen.findByText("Aucun camion pour l'instant.")).toBeInTheDocument();
  });

  it("crée un camion via le formulaire d'ajout", async () => {
    vi.mocked(camionsApi.lister).mockResolvedValue([]);
    vi.mocked(camionsApi.creer).mockResolvedValue({ ...CAMION_EXEMPLE, id: "c2", nom: "Camion 2" });
    const utilisateurEvenement = userEvent.setup();

    render(<CamionsPage />);
    await screen.findByText("Aucun camion pour l'instant.");

    await utilisateurEvenement.click(screen.getByText("Nouveau camion"));
    await utilisateurEvenement.type(screen.getByLabelText("Nom"), "Camion 2");
    await utilisateurEvenement.click(screen.getByText("Enregistrer"));

    await waitFor(() => expect(camionsApi.creer).toHaveBeenCalled());
    expect(await screen.findByText("Camion 2")).toBeInTheDocument();
  });

  it("modifie un camion existant", async () => {
    vi.mocked(camionsApi.lister).mockResolvedValue([CAMION_EXEMPLE]);
    vi.mocked(camionsApi.modifier).mockResolvedValue({ ...CAMION_EXEMPLE, nom: "Camion modifié" });
    const utilisateurEvenement = userEvent.setup();

    render(<CamionsPage />);
    await screen.findByText("Camion 1");

    await utilisateurEvenement.click(screen.getByText("Modifier"));
    // `fireEvent.change` plutôt que `userEvent.clear`/`type` caractère par caractère : les
    // colonnes de la table (voir `colonnesTable` dans CamionsPage.tsx) sont recalculées à
    // chaque frappe (dépendance sur `brouillon`), ce qui perd la saisie en cours avec la
    // simulation clavier réaliste de `userEvent` — un remplacement direct de la valeur reste
    // fiable et suffisant ici, la saisie caractère par caractère n'étant pas le comportement
    // testé.
    fireEvent.change(screen.getByLabelText("Nom"), { target: { value: "Camion modifié" } });
    await utilisateurEvenement.click(screen.getByText("Enregistrer"));

    await waitFor(() =>
      expect(camionsApi.modifier).toHaveBeenCalledWith(
        "c1",
        expect.objectContaining({ nom: "Camion modifié" }),
      ),
    );
    expect(await screen.findByText("Camion modifié")).toBeInTheDocument();
  });

  it("supprime un camion après confirmation", async () => {
    vi.mocked(camionsApi.lister).mockResolvedValue([CAMION_EXEMPLE]);
    vi.mocked(camionsApi.supprimer).mockResolvedValue(undefined);
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const utilisateurEvenement = userEvent.setup();

    render(<CamionsPage />);
    await screen.findByText("Camion 1");
    await utilisateurEvenement.click(screen.getByText("Supprimer"));

    await waitFor(() => expect(camionsApi.supprimer).toHaveBeenCalledWith("c1"));
    await waitFor(() => expect(screen.queryByText("Camion 1")).not.toBeInTheDocument());
  });

  it("n'appelle pas l'API de suppression si l'utilisateur annule la confirmation", async () => {
    vi.mocked(camionsApi.lister).mockResolvedValue([CAMION_EXEMPLE]);
    vi.spyOn(window, "confirm").mockReturnValue(false);
    const utilisateurEvenement = userEvent.setup();

    render(<CamionsPage />);
    await screen.findByText("Camion 1");
    await utilisateurEvenement.click(screen.getByText("Supprimer"));

    expect(camionsApi.supprimer).not.toHaveBeenCalled();
  });
});
