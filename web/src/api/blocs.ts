import { api } from "./client";
import type { Bloc, BlocEcriture, LigneCompositionBloc } from "./types";

export interface AllocationBoite {
  boite_id: string;
  produit_id: string;
  nombre_boites: number;
}

export interface EstimationComposition {
  longueur_cm: number;
  largeur_cm: number;
  hauteur_cm: number;
  poids_kg: number;
  allocations: AllocationBoite[];
  avertissements: string[];
}

export const blocsApi = {
  lister: (corbeille = false): Promise<Bloc[]> =>
    api.get<Bloc[]>(`/blocs${corbeille ? "?corbeille=true" : ""}`),
  creer: (donnees: BlocEcriture): Promise<Bloc> => api.post<Bloc>("/blocs", donnees),
  modifier: (id: string, donnees: BlocEcriture): Promise<Bloc> =>
    api.put<Bloc>(`/blocs/${id}`, donnees),
  mettreALaCorbeille: (id: string): Promise<Bloc> => api.delete<Bloc>(`/blocs/${id}`),
  restaurer: (id: string): Promise<Bloc> => api.post<Bloc>(`/blocs/${id}/restaurer`),
  estimerComposition: (
    composition: LigneCompositionBloc[],
    blocIdExclu?: string,
  ): Promise<EstimationComposition> =>
    api.post<EstimationComposition>("/blocs/estimer-composition", {
      composition,
      bloc_id_exclu: blocIdExclu ?? null,
    }),
};
