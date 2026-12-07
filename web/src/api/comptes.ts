import { api } from "./client";
import type { CompteProvisionneCreeLecture, CompteProvisionneEcriture, CompteProvisionneLecture } from "./types";

export const comptesApi = {
  lister: (): Promise<CompteProvisionneLecture[]> =>
    api.get<CompteProvisionneLecture[]>("/comptes-provisionnes"),
  creer: (donnees: CompteProvisionneEcriture): Promise<CompteProvisionneCreeLecture> =>
    api.post<CompteProvisionneCreeLecture>("/comptes-provisionnes", donnees),
  revoquer: (id: string): Promise<void> => api.post(`/comptes-provisionnes/${id}/revoquer`),
  reactiver: (id: string): Promise<void> => api.post(`/comptes-provisionnes/${id}/reactiver`),
};
