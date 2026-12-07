import { api } from "./client";
import type { Camion, CamionEcriture } from "./types";

export const camionsApi = {
  lister: (): Promise<Camion[]> => api.get<Camion[]>("/camions"),
  creer: (donnees: CamionEcriture): Promise<Camion> => api.post<Camion>("/camions", donnees),
  modifier: (id: string, donnees: CamionEcriture): Promise<Camion> =>
    api.put<Camion>(`/camions/${id}`, donnees),
  supprimer: (id: string): Promise<void> => api.delete(`/camions/${id}`),
};
