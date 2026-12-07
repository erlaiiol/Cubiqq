// Helpers de résolution de contexte partagés entre les écrans de capture terrain (voir
// docs/phase/phase-40-declaration-perte-produit.md et
// docs/phase/phase-41-capture-terrain-validation-qr.md) — extraits de `PertesAValiderPage.tsx`
// pour être réutilisés par `AValiderPage.tsx` sans duplication : les deux écrans résolvent le
// même contexte tâche/trajet/arrêt/lieu/produit depuis les identifiants bruts renvoyés par
// l'API.
import type { Arret, Lieu, Produit, Tache, Trajet, TypeTache } from "../api/types";
import { TypeTache as TypeTacheValeurs } from "../api/types";

export const LIBELLES_TYPE_TACHE: Record<TypeTache, string> = {
  [TypeTacheValeurs.CHARGEMENT]: "Chargement",
  [TypeTacheValeurs.DEPOT]: "Dépôt",
  [TypeTacheValeurs.RECUPERATION]: "Récupération",
  [TypeTacheValeurs.DECHARGEMENT]: "Déchargement",
};

export interface Ressources {
  taches: Tache[];
  trajets: Trajet[];
  arrets: Arret[];
  lieux: Lieu[];
  produits: Produit[];
}

export const RESSOURCES_VIDES: Ressources = {
  taches: [],
  trajets: [],
  arrets: [],
  lieux: [],
  produits: [],
};

/** Résout une tâche en un libellé "Type — trajet X — arrêt Y (lieu Z)", avec repli sur
 * l'identifiant brut si une ressource liée est introuvable. */
export function libelleTache(tacheId: string, ressources: Ressources): string {
  const tache = ressources.taches.find((t) => t.id === tacheId);
  if (!tache) return `Tâche ${tacheId}`;

  const morceaux = [LIBELLES_TYPE_TACHE[tache.type_tache]];

  const trajet = ressources.trajets.find((t) => t.id === tache.trajet_id);
  morceaux.push(trajet ? `trajet ${trajet.nom}` : "trajet inconnu");

  if (tache.arret_id) {
    const arret = ressources.arrets.find((a) => a.id === tache.arret_id);
    if (arret) {
      const lieu = arret.lieu_id ? ressources.lieux.find((l) => l.id === arret.lieu_id) : null;
      morceaux.push(`arrêt ${arret.libelle}${lieu ? ` (${lieu.nom})` : ""}`);
    } else {
      morceaux.push("arrêt inconnu");
    }
  }

  return morceaux.join(" — ");
}

export function nomProduit(produitId: string, produits: Produit[]): string {
  return produits.find((p) => p.id === produitId)?.nom ?? `Produit ${produitId}`;
}

export function libelleDeclarant(utilisateurId: string): string {
  // Aucun endpoint de résolution `Utilisateur` → email n'existe côté API (`declare_par_id`/
  // `cree_par_id`/`valide_par_id` référencent un `Utilisateur`, jamais un `Employe`) — repli sur
  // l'identifiant brut tronqué.
  return `Compte ${utilisateurId.slice(0, 8)}…`;
}
