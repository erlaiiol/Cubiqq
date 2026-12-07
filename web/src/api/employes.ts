import { api } from "./client";
import type {
  Employe,
  EmployeEcriture,
  HabiliteEmploye,
  HabiliteEmployeEcriture,
  IndisponibiliteEmploye,
  IndisponibiliteEmployeEcriture,
} from "./types";

export const employesApi = {
  lister: (corbeille = false): Promise<Employe[]> =>
    api.get<Employe[]>(`/employes${corbeille ? "?corbeille=true" : ""}`),
  creer: (donnees: EmployeEcriture): Promise<Employe> => api.post<Employe>("/employes", donnees),
  modifier: (id: string, donnees: EmployeEcriture): Promise<Employe> =>
    api.put<Employe>(`/employes/${id}`, donnees),
  mettreALaCorbeille: (id: string): Promise<Employe> => api.delete<Employe>(`/employes/${id}`),
  restaurer: (id: string): Promise<Employe> => api.post<Employe>(`/employes/${id}/restaurer`),
  listerHabilitations: (id: string): Promise<HabiliteEmploye[]> =>
    api.get<HabiliteEmploye[]>(`/employes/${id}/habilitations`),
  creerHabilitation: (id: string, donnees: HabiliteEmployeEcriture): Promise<HabiliteEmploye> =>
    api.post<HabiliteEmploye>(`/employes/${id}/habilitations`, donnees),
  supprimerHabilitation: (employeId: string, habilitationId: string): Promise<void> =>
    api.delete(`/employes/${employeId}/habilitations/${habilitationId}`),
  listerIndisponibilites: (id: string): Promise<IndisponibiliteEmploye[]> =>
    api.get<IndisponibiliteEmploye[]>(`/employes/${id}/indisponibilites`),
  creerIndisponibilite: (
    id: string,
    donnees: IndisponibiliteEmployeEcriture,
  ): Promise<IndisponibiliteEmploye> =>
    api.post<IndisponibiliteEmploye>(`/employes/${id}/indisponibilites`, donnees),
  supprimerIndisponibilite: (employeId: string, indisponibiliteId: string): Promise<void> =>
    api.delete(`/employes/${employeId}/indisponibilites/${indisponibiliteId}`),
};
