import { api } from "./client";
import type { Journee, JourneeEcriture } from "./types";

export const journeesApi = {
  lister: (corbeille = false): Promise<Journee[]> =>
    api.get<Journee[]>(`/journees${corbeille ? "?corbeille=true" : ""}`),
  creer: (donnees: JourneeEcriture): Promise<Journee> => api.post<Journee>("/journees", donnees),
  modifier: (id: string, donnees: JourneeEcriture): Promise<Journee> =>
    api.put<Journee>(`/journees/${id}`, donnees),
  mettreALaCorbeille: (id: string): Promise<Journee> => api.delete<Journee>(`/journees/${id}`),
  restaurer: (id: string): Promise<Journee> => api.post<Journee>(`/journees/${id}/restaurer`),
};
