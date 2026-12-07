// Connexion et gestion du jeton JWT côté web. `/auth/connexion` attend un corps
// `application/x-www-form-urlencoded` (`OAuth2PasswordRequestForm` côté FastAPI, voir
// api/routers/auth.py) — traité à part de `api/client.ts` qui envoie toujours du JSON.

import { API_BASE_URL, ApiError, api, definirJeton } from "./client";
import type { Utilisateur } from "./types";

const CLE_STOCKAGE_JETON = "cubiqq_jeton";

interface Jeton {
  access_token: string;
  token_type: string;
}

export function jetonStocke(): string | null {
  return localStorage.getItem(CLE_STOCKAGE_JETON);
}

export function stockerJeton(jeton: string): void {
  localStorage.setItem(CLE_STOCKAGE_JETON, jeton);
  definirJeton(jeton);
}

export function effacerJeton(): void {
  localStorage.removeItem(CLE_STOCKAGE_JETON);
  definirJeton(null);
}

export async function connecter(email: string, motDePasse: string): Promise<string> {
  const reponse = await fetch(`${API_BASE_URL}/auth/connexion`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ username: email, password: motDePasse }),
  });
  if (!reponse.ok) {
    throw new ApiError(reponse.status, "Email ou mot de passe incorrect.");
  }
  const jeton = (await reponse.json()) as Jeton;
  return jeton.access_token;
}

export function lireProfil(): Promise<Utilisateur> {
  return api.get<Utilisateur>("/auth/moi");
}

/** `null` sur les deux champs réinitialise aux valeurs par défaut du moteur (voir
 * `engine/validation.py::MARGE_SECURITE_CM_DEFAUT`/`MARGE_SECURITE_VOLUME_RATIO_DEFAUT`,
 * appliquées côté serveur par `api/routers/calculs.py` quand ces préférences sont absentes). */
export function modifierPreferences(
  margeCm: number | null,
  margeVolumeRatio: number | null,
): Promise<Utilisateur> {
  return api.put<Utilisateur>("/auth/moi/preferences", {
    marge_cm: margeCm,
    marge_volume_ratio: margeVolumeRatio,
  });
}
