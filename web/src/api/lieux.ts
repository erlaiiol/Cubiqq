import { api } from "./client";
import type { Lieu, LieuEcriture, ObservationLieu, ObservationLieuEcriture } from "./types";

export const lieuxApi = {
  lister: (corbeille = false): Promise<Lieu[]> =>
    api.get<Lieu[]>(`/lieux${corbeille ? "?corbeille=true" : ""}`),
  creer: (donnees: LieuEcriture): Promise<Lieu> => api.post<Lieu>("/lieux", donnees),
  modifier: (id: string, donnees: LieuEcriture): Promise<Lieu> =>
    api.put<Lieu>(`/lieux/${id}`, donnees),
  mettreALaCorbeille: (id: string): Promise<Lieu> => api.delete<Lieu>(`/lieux/${id}`),
  restaurer: (id: string): Promise<Lieu> => api.post<Lieu>(`/lieux/${id}/restaurer`),
  listerObservations: (id: string): Promise<ObservationLieu[]> =>
    api.get<ObservationLieu[]>(`/lieux/${id}/observations`),
  creerObservation: (id: string, donnees: ObservationLieuEcriture): Promise<ObservationLieu> =>
    api.post<ObservationLieu>(`/lieux/${id}/observations`, donnees),
  // Capture terrain (voir docs/phase/phase-41-capture-terrain-validation-qr.md).
  validerObservation: (lieuId: string, observationId: string): Promise<ObservationLieu> =>
    api.post<ObservationLieu>(`/lieux/${lieuId}/observations/${observationId}/valider`),
  rejeterObservation: (
    lieuId: string,
    observationId: string,
    commentaireRejet?: string,
  ): Promise<ObservationLieu> =>
    api.post<ObservationLieu>(`/lieux/${lieuId}/observations/${observationId}/rejeter`, {
      commentaire_rejet: commentaireRejet ?? null,
    }),
};
