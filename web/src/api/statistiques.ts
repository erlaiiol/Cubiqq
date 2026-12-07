import { api } from "./client";
import type { StatistiquesComptables } from "./types";

export const statistiquesApi = {
  comptabilite: (debut: string, fin: string): Promise<StatistiquesComptables> =>
    api.get<StatistiquesComptables>(`/statistiques/comptabilite?debut=${debut}&fin=${fin}`),
};
