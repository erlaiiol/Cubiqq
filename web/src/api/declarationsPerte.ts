import { api } from "./client";
import type { DeclarationPerteLecture } from "./types";

export const declarationsPerteApi = {
  lister: (statut?: string): Promise<DeclarationPerteLecture[]> =>
    api.get<DeclarationPerteLecture[]>(`/declarations-perte${statut ? `?statut=${statut}` : ""}`),
  lire: (id: string): Promise<DeclarationPerteLecture> =>
    api.get<DeclarationPerteLecture>(`/declarations-perte/${id}`),
  valider: (id: string): Promise<DeclarationPerteLecture> =>
    api.post<DeclarationPerteLecture>(`/declarations-perte/${id}/valider`),
  rejeter: (id: string, commentaireRejet?: string): Promise<DeclarationPerteLecture> =>
    api.post<DeclarationPerteLecture>(`/declarations-perte/${id}/rejeter`, {
      commentaire_rejet: commentaireRejet ?? null,
    }),
};
