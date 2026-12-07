import { api } from "./client";
import type {
  Client,
  ClientEcriture,
  HistoriqueClient,
  ObservationClient,
  ObservationClientEcriture,
  StatutRelationClient,
} from "./types";

export const clientsApi = {
  lister: (corbeille = false): Promise<Client[]> =>
    api.get<Client[]>(`/clients${corbeille ? "?corbeille=true" : ""}`),
  creer: (donnees: ClientEcriture): Promise<Client> => api.post<Client>("/clients", donnees),
  modifier: (id: string, donnees: ClientEcriture): Promise<Client> =>
    api.put<Client>(`/clients/${id}`, donnees),
  mettreALaCorbeille: (id: string): Promise<Client> => api.delete<Client>(`/clients/${id}`),
  restaurer: (id: string): Promise<Client> => api.post<Client>(`/clients/${id}/restaurer`),
  ajusterStatutRelation: (id: string, statut_relation: StatutRelationClient | null): Promise<Client> =>
    api.patch<Client>(`/clients/${id}/statut-relation`, { statut_relation }),
  historique: (id: string): Promise<HistoriqueClient> =>
    api.get<HistoriqueClient>(`/clients/${id}/historique`),
  listerObservations: (id: string): Promise<ObservationClient[]> =>
    api.get<ObservationClient[]>(`/clients/${id}/observations`),
  creerObservation: (id: string, donnees: ObservationClientEcriture): Promise<ObservationClient> =>
    api.post<ObservationClient>(`/clients/${id}/observations`, donnees),
  // Capture terrain (voir docs/phase/phase-41-capture-terrain-validation-qr.md).
  validerObservation: (clientId: string, observationId: string): Promise<ObservationClient> =>
    api.post<ObservationClient>(`/clients/${clientId}/observations/${observationId}/valider`),
  rejeterObservation: (
    clientId: string,
    observationId: string,
    commentaireRejet?: string,
  ): Promise<ObservationClient> =>
    api.post<ObservationClient>(`/clients/${clientId}/observations/${observationId}/rejeter`, {
      commentaire_rejet: commentaireRejet ?? null,
    }),
};
