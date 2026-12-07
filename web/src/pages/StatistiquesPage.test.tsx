import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { statistiquesApi } from "../api/statistiques";
import type { StatistiquesComptables } from "../api/types";
import { StatistiquesPage } from "./StatistiquesPage";

vi.mock("../api/statistiques", () => ({
  statistiquesApi: {
    comptabilite: vi.fn(),
  },
}));

const STATISTIQUES_EXEMPLE: StatistiquesComptables = {
  par_journee: [
    { date: "2026-09-15", nb_missions: 2, valeur_totale_eur: 1200.5, poids_total_kg: 3400 },
  ],
  par_camion: [
    {
      camion_id: "c1",
      camion_nom: "Camion 1",
      nb_etapes: 5,
      taux_remplissage_poids_moyen: 0.82,
      taux_remplissage_volume_moyen: 0.6,
    },
  ],
};

beforeEach(() => {
  vi.clearAllMocks();
});

describe("StatistiquesPage", () => {
  it("affiche les statistiques chargées", async () => {
    vi.mocked(statistiquesApi.comptabilite).mockResolvedValue(STATISTIQUES_EXEMPLE);
    render(<StatistiquesPage />);

    expect(await screen.findByText("Camion 1")).toBeInTheDocument();
    expect(screen.getByText("1200.50")).toBeInTheDocument();
    expect(screen.getByText("82 %")).toBeInTheDocument();
  });

  it("affiche un message quand il n'y a aucune donnée", async () => {
    vi.mocked(statistiquesApi.comptabilite).mockResolvedValue({ par_journee: [], par_camion: [] });
    render(<StatistiquesPage />);

    expect(await screen.findAllByText("Aucune donnée sur cette période.")).toHaveLength(2);
  });
});
