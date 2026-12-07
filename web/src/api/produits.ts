import { api } from "./client";
import type { Produit, ProduitEcriture } from "./types";

export const produitsApi = {
  lister: (corbeille = false): Promise<Produit[]> =>
    api.get<Produit[]>(`/produits${corbeille ? "?corbeille=true" : ""}`),
  creer: (donnees: ProduitEcriture): Promise<Produit> => api.post<Produit>("/produits", donnees),
  modifier: (id: string, donnees: ProduitEcriture): Promise<Produit> =>
    api.put<Produit>(`/produits/${id}`, donnees),
  mettreALaCorbeille: (id: string): Promise<Produit> => api.delete<Produit>(`/produits/${id}`),
  restaurer: (id: string): Promise<Produit> => api.post<Produit>(`/produits/${id}/restaurer`),
};
