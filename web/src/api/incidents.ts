import { api } from "./client";
import type { IncidentOperationnelLecture } from "./types";

// Client minimal pour le journal d'incidents opérationnels (voir
// docs/phase/phase-34-journal-incidents-operationnels.md) — seules les actions manager de
// validation/rejet de la capture terrain sont nécessaires côté web pour l'instant (voir
// docs/phase/phase-41-capture-terrain-validation-qr.md) ; le CRUD complet n'a pas d'écran web
// dédié à ce jour.
export const incidentsApi = {
  valider: (id: string): Promise<IncidentOperationnelLecture> =>
    api.post<IncidentOperationnelLecture>(`/incidents/${id}/valider`),
  rejeter: (id: string, commentaireRejet?: string): Promise<IncidentOperationnelLecture> =>
    api.post<IncidentOperationnelLecture>(`/incidents/${id}/rejeter`, {
      commentaire_rejet: commentaireRejet ?? null,
    }),
};
