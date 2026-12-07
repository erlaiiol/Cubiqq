import { api } from "./client";
import type { Tache, TacheEcriture } from "./types";

export const tachesApi = {
  lister: (corbeille = false): Promise<Tache[]> =>
    api.get<Tache[]>(`/taches${corbeille ? "?corbeille=true" : ""}`),
  creer: (donnees: TacheEcriture): Promise<Tache> => api.post<Tache>("/taches", donnees),
  modifier: (id: string, donnees: TacheEcriture): Promise<Tache> =>
    api.put<Tache>(`/taches/${id}`, donnees),
  mettreALaCorbeille: (id: string): Promise<Tache> => api.delete<Tache>(`/taches/${id}`),
  restaurer: (id: string): Promise<Tache> => api.post<Tache>(`/taches/${id}/restaurer`),
};
