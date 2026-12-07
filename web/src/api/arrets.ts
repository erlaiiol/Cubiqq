import { api, telechargerFichier } from "./client";
import type { Arret, ArretEcriture } from "./types";

export const arretsApi = {
  lister: (corbeille = false): Promise<Arret[]> =>
    api.get<Arret[]>(`/arrets${corbeille ? "?corbeille=true" : ""}`),
  creer: (donnees: ArretEcriture): Promise<Arret> => api.post<Arret>("/arrets", donnees),
  modifier: (id: string, donnees: ArretEcriture): Promise<Arret> =>
    api.put<Arret>(`/arrets/${id}`, donnees),
  mettreALaCorbeille: (id: string): Promise<Arret> => api.delete<Arret>(`/arrets/${id}`),
  restaurer: (id: string): Promise<Arret> => api.post<Arret>(`/arrets/${id}/restaurer`),
  telechargerFicheClientPdf: (id: string, libelleArret: string): Promise<void> =>
    telechargerFichier(`/arrets/${id}/fiche-client.pdf`, `fiche-client-${libelleArret}.pdf`),
};
