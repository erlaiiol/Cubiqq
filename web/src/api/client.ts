// Client HTTP minimal vers l'API FastAPI (voir app/lib/api/api_client.dart pour
// l'équivalent Flutter). Le jeton JWT est gardé en mémoire dans ce module (pas seulement en
// `localStorage`, voir docs/phase/phase-35-app-web-fondations.md) — évite de relire le
// stockage à chaque requête.

export const API_BASE_URL: string =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "http://localhost:8000";

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

let jetonCourant: string | null = null;

export function definirJeton(jeton: string | null): void {
  jetonCourant = jeton;
}

async function extraireMessageErreur(reponse: Response): Promise<string> {
  const corps: unknown = await reponse.json().catch(() => null);
  if (corps && typeof corps === "object" && "detail" in corps) {
    const detail = (corps as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
  }
  return `Erreur ${reponse.status}.`;
}

async function requete<T>(chemin: string, options: RequestInit = {}): Promise<T> {
  const entetes = new Headers(options.headers);
  if (jetonCourant) entetes.set("Authorization", `Bearer ${jetonCourant}`);
  if (options.body) entetes.set("Content-Type", "application/json");

  const reponse = await fetch(`${API_BASE_URL}${chemin}`, { ...options, headers: entetes });
  if (!reponse.ok) {
    throw new ApiError(reponse.status, await extraireMessageErreur(reponse));
  }
  if (reponse.status === 204) return undefined as T;
  return (await reponse.json()) as T;
}

async function requeteBlob(chemin: string): Promise<Blob> {
  const entetes = new Headers();
  if (jetonCourant) entetes.set("Authorization", `Bearer ${jetonCourant}`);
  const reponse = await fetch(`${API_BASE_URL}${chemin}`, { headers: entetes });
  if (!reponse.ok) {
    throw new ApiError(reponse.status, await extraireMessageErreur(reponse));
  }
  return reponse.blob();
}

/** Charge une ressource binaire authentifiée (logo, rendus SVG de calcul) et renvoie une URL
 * `blob:` utilisable dans `<img src>` — l'appelant est responsable de `URL.revokeObjectURL`
 * une fois l'image plus affichée (changement de sélection, démontage). */
export async function chargerFichierUrl(chemin: string): Promise<string> {
  return URL.createObjectURL(await requeteBlob(chemin));
}

/** Télécharge un fichier authentifié (fiches PDF) — un simple lien `<a href>` ne porterait pas
 * le jeton JWT, l'API ne peut donc pas être appelée directement depuis un lien de navigateur. */
export async function telechargerFichier(chemin: string, nomFichier: string): Promise<void> {
  const url = await chargerFichierUrl(chemin);
  const lien = document.createElement("a");
  lien.href = url;
  lien.download = nomFichier;
  lien.click();
  URL.revokeObjectURL(url);
}

/** Envoie un fichier en `multipart/form-data` (logo entreprise) — `requete` force
 * `Content-Type: application/json` dès qu'un corps est présent, incompatible avec `FormData`
 * (le navigateur doit fixer lui-même la frontière `multipart`). */
export async function televerserFichier(chemin: string, champ: string, fichier: File): Promise<void> {
  const corps = new FormData();
  corps.append(champ, fichier);
  const entetes = new Headers();
  if (jetonCourant) entetes.set("Authorization", `Bearer ${jetonCourant}`);
  const reponse = await fetch(`${API_BASE_URL}${chemin}`, { method: "PUT", headers: entetes, body: corps });
  if (!reponse.ok) {
    throw new ApiError(reponse.status, await extraireMessageErreur(reponse));
  }
}

export const api = {
  get: <T>(chemin: string): Promise<T> => requete<T>(chemin),
  post: <T>(chemin: string, corps?: unknown): Promise<T> =>
    requete<T>(chemin, { method: "POST", body: JSON.stringify(corps) }),
  put: <T>(chemin: string, corps: unknown): Promise<T> =>
    requete<T>(chemin, { method: "PUT", body: JSON.stringify(corps) }),
  patch: <T>(chemin: string, corps: unknown): Promise<T> =>
    requete<T>(chemin, { method: "PATCH", body: JSON.stringify(corps) }),
  // Générique (par défaut `void`) : les suppressions "corbeille" (produits/boîtes/blocs...)
  // renvoient l'entité modifiée (200), contrairement au hard delete des camions (204, voir
  // CamionsPage.tsx) — un seul point d'appel HTTP pour les deux formes.
  delete: <T = void>(chemin: string): Promise<T> => requete<T>(chemin, { method: "DELETE" }),
};
