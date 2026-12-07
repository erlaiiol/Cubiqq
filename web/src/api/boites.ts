import { api } from "./client";
import type { Boite, BoiteEcriture } from "./types";

export const boitesApi = {
  lister: (corbeille = false): Promise<Boite[]> =>
    api.get<Boite[]>(`/boites${corbeille ? "?corbeille=true" : ""}`),
  creer: (donnees: BoiteEcriture): Promise<Boite> => api.post<Boite>("/boites", donnees),
  modifier: (id: string, donnees: BoiteEcriture): Promise<Boite> =>
    api.put<Boite>(`/boites/${id}`, donnees),
  mettreALaCorbeille: (id: string): Promise<Boite> => api.delete<Boite>(`/boites/${id}`),
  restaurer: (id: string): Promise<Boite> => api.post<Boite>(`/boites/${id}/restaurer`),
};
