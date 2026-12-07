import { api } from "./client";
import type { Calcul, Mission, MissionEcriture, PlanificationMissionDemande } from "./types";

export const missionsApi = {
  lister: (corbeille = false): Promise<Mission[]> =>
    api.get<Mission[]>(`/missions${corbeille ? "?corbeille=true" : ""}`),
  creer: (donnees: MissionEcriture): Promise<Mission> => api.post<Mission>("/missions", donnees),
  modifier: (id: string, donnees: MissionEcriture): Promise<Mission> =>
    api.put<Mission>(`/missions/${id}`, donnees),
  mettreALaCorbeille: (id: string): Promise<Mission> => api.delete<Mission>(`/missions/${id}`),
  restaurer: (id: string): Promise<Mission> => api.post<Mission>(`/missions/${id}/restaurer`),
  demarrer: (id: string): Promise<Mission> => api.post<Mission>(`/missions/${id}/demarrer`),
  cloturer: (id: string): Promise<Mission> => api.post<Mission>(`/missions/${id}/cloturer`),
  planifier: (id: string, donnees: PlanificationMissionDemande): Promise<Calcul> =>
    api.post<Calcul>(`/missions/${id}/planifier`, donnees),
};
