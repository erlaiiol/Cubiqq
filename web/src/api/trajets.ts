import { api, telechargerFichier } from "./client";
import type {
  FraisTrajet,
  FraisTrajetEcriture,
  Trajet,
  TrajetAValiderLecture,
  TrajetEcriture,
} from "./types";

export const trajetsApi = {
  lister: (corbeille = false): Promise<Trajet[]> =>
    api.get<Trajet[]>(`/trajets${corbeille ? "?corbeille=true" : ""}`),
  creer: (donnees: TrajetEcriture): Promise<Trajet> => api.post<Trajet>("/trajets", donnees),
  modifier: (id: string, donnees: TrajetEcriture): Promise<Trajet> =>
    api.put<Trajet>(`/trajets/${id}`, donnees),
  mettreALaCorbeille: (id: string): Promise<Trajet> => api.delete<Trajet>(`/trajets/${id}`),
  restaurer: (id: string): Promise<Trajet> => api.post<Trajet>(`/trajets/${id}/restaurer`),
  listerFrais: (id: string): Promise<FraisTrajet[]> =>
    api.get<FraisTrajet[]>(`/trajets/${id}/frais`),
  creerFrais: (id: string, donnees: FraisTrajetEcriture): Promise<FraisTrajet> =>
    api.post<FraisTrajet>(`/trajets/${id}/frais`, donnees),
  telechargerFichePdf: (id: string, nomTrajet: string): Promise<void> =>
    telechargerFichier(`/trajets/${id}/fiche-trajet.pdf`, `fiche-trajet-${nomTrajet}.pdf`),
  // Écran "à valider" ouvert par le scan du QR pointeur ou la sélection manuelle du trajet (voir
  // docs/phase/phase-41-capture-terrain-validation-qr.md).
  aValider: (id: string): Promise<TrajetAValiderLecture> =>
    api.get<TrajetAValiderLecture>(`/trajets/${id}/a-valider`),
};
