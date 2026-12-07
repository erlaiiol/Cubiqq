import { api, ApiError, chargerFichierUrl, televerserFichier } from "./client";

export const entrepriseApi = {
  /** `null` si aucun logo n'est configuré (404, pas une erreur applicative). */
  urlLogo: async (): Promise<string | null> => {
    try {
      return await chargerFichierUrl("/entreprise/logo");
    } catch (exc) {
      if (exc instanceof ApiError && exc.status === 404) return null;
      throw exc;
    }
  },
  definirLogo: (fichier: File): Promise<void> => televerserFichier("/entreprise/logo", "fichier", fichier),
  supprimerLogo: (): Promise<void> => api.delete("/entreprise/logo"),
};
