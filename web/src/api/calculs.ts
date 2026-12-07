import { api, chargerFichierUrl } from "./client";
import type { Calcul, CalculLecture } from "./types";

function suffixeEtape(etape: number | null): string {
  return etape === null ? "" : `?etape=${etape}`;
}

export const calculsApi = {
  lister: (): Promise<Calcul[]> => api.get<Calcul[]>("/calculs"),
  lire: (id: string): Promise<CalculLecture> => api.get<CalculLecture>(`/calculs/${id}`),
  // Calcul "ad hoc" (hors mission) — sélection libre de camions/blocs, voir l'écran Flutter
  // équivalent `calcul_screen.dart`. Distinct de la planification automatique d'une mission
  // (`missionsApi.planifier`), qui dérive elle-même sa flotte/ses blocs depuis les tâches.
  lancer: (camionIds: string[], blocIds: string[]): Promise<Calcul> =>
    api.post<Calcul>("/calculs", { camion_ids: camionIds, bloc_ids: blocIds }),
  urlVueDessus: (calculId: string, camionId: string, etape: number | null): Promise<string> =>
    chargerFichierUrl(`/calculs/${calculId}/camions/${camionId}/vue-dessus.svg${suffixeEtape(etape)}`),
  urlVueArriere: (calculId: string, camionId: string, etape: number | null): Promise<string> =>
    chargerFichierUrl(`/calculs/${calculId}/camions/${camionId}/vue-arriere.svg${suffixeEtape(etape)}`),
};
