import { useCallback, useEffect, useState } from "react";
import { arretsApi } from "../api/arrets";
import { ApiError } from "../api/client";
import { clientsApi } from "../api/clients";
import { declarationsPerteApi } from "../api/declarationsPerte";
import { incidentsApi } from "../api/incidents";
import { lieuxApi } from "../api/lieux";
import { produitsApi } from "../api/produits";
import { tachesApi } from "../api/taches";
import { trajetsApi } from "../api/trajets";
import type {
  Client,
  DeclarationPerteLecture,
  IncidentOperationnelLecture,
  ObservationClient,
  ObservationLieu,
  TrajetAValiderLecture,
} from "../api/types";
import { ScannerQr } from "../components/ScannerQr";
import { libelleDeclarant, libelleTache, nomProduit, RESSOURCES_VIDES, type Ressources } from "./captureTerrain";

const A_VALIDER_VIDE: TrajetAValiderLecture = {
  observations_client: [],
  observations_lieu: [],
  incidents: [],
  declarations_perte: [],
};

const LIBELLES_CATEGORIE_OBSERVATION_CLIENT: Record<string, string> = {
  qualite: "Qualité",
  defaut: "Défaut",
  comportement: "Comportement",
  autre: "Autre",
};

const LIBELLES_CATEGORIE_OBSERVATION_LIEU: Record<string, string> = {
  qualite: "Qualité",
  defaut: "Défaut",
  autre: "Autre",
};

const LIBELLES_CATEGORIE_INCIDENT: Record<string, string> = {
  retard: "Retard",
  dommage: "Dommage",
  accident: "Accident",
  autre: "Autre",
};

function nomClient(clientId: string, clients: Client[]): string {
  return clients.find((c) => c.id === clientId)?.nom ?? `Client ${clientId}`;
}

function nomLieu(lieuId: string, ressources: Ressources): string {
  return ressources.lieux.find((l) => l.id === lieuId)?.nom ?? `Lieu ${lieuId}`;
}

/** Contexte d'un incident : rattaché à exactement une entité (voir
 * `IncidentOperationnelEcriture`) — pour une capture terrain agrégée par trajet, c'est toujours
 * `trajet_id` ou `tache_id` (jamais mission/camion/bloc, voir la requête OR de
 * `GET /trajets/{id}/a-valider`, `api/routers/trajets.py`). */
function contexteIncident(incident: IncidentOperationnelLecture, ressources: Ressources): string {
  if (incident.tache_id) return libelleTache(incident.tache_id, ressources);
  if (incident.trajet_id) {
    const trajet = ressources.trajets.find((t) => t.id === incident.trajet_id);
    return trajet ? `Trajet ${trajet.nom}` : `Trajet ${incident.trajet_id}`;
  }
  return "Contexte inconnu";
}

/** Écran "à valider" (voir docs/phase/phase-41-capture-terrain-validation-qr.md) — ouvert soit
 * par le scan du QR pointeur affiché sur le mobile de l'employé à la clôture d'un trajet (le QR
 * n'encode que le `trajet_id`, jamais les données elles-mêmes), soit par sélection manuelle du
 * trajet dans une liste (usage sans caméra). Agrège et permet de valider/rejeter les quatre types
 * de capture terrain en statut `DECLAREE` : observations client, observations lieu, incidents
 * opérationnels, déclarations de perte (cette dernière déjà couverte par
 * `PertesAValiderPage.tsx` en tant qu'écran dédié — reprise ici pour la vue agrégée par trajet). */
export function AValiderPage() {
  const [ressources, setRessources] = useState<Ressources>(RESSOURCES_VIDES);
  const [clients, setClients] = useState<Client[]>([]);
  const [chargementRessources, setChargementRessources] = useState(true);
  const [trajetId, setTrajetId] = useState<string | null>(null);
  const [donnees, setDonnees] = useState<TrajetAValiderLecture>(A_VALIDER_VIDE);
  const [chargementAValider, setChargementAValider] = useState(false);
  const [scannerActif, setScannerActif] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [actionEnCoursId, setActionEnCoursId] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      tachesApi.lister(),
      trajetsApi.lister(),
      arretsApi.lister(),
      lieuxApi.lister(),
      produitsApi.lister(),
      clientsApi.lister(),
    ])
      .then(([taches, trajets, arrets, lieux, produits, clientsCharges]) => {
        setRessources({ taches, trajets, arrets, lieux, produits });
        setClients(clientsCharges);
      })
      .catch((exc: unknown) =>
        setErreur(exc instanceof ApiError ? exc.message : "Impossible de charger les ressources."),
      )
      .finally(() => setChargementRessources(false));
  }, []);

  const selectionnerTrajet = useCallback((id: string): void => {
    setTrajetId(id);
    setScannerActif(false);
    setDonnees(A_VALIDER_VIDE);
    setChargementAValider(true);
    setErreur(null);
    setMessage(null);
    trajetsApi
      .aValider(id)
      .then(setDonnees)
      .catch((exc: unknown) =>
        setErreur(
          exc instanceof ApiError ? exc.message : "Impossible de charger les captures à valider.",
        ),
      )
      .finally(() => setChargementAValider(false));
  }, []);

  /** Un seul point d'exécution valider/rejeter pour les quatre types de capture — chacun a sa
   * propre signature d'appel API (voir `clientsApi.validerObservation`/`lieuxApi.validerObservation`/
   * `incidentsApi.valider`/`declarationsPerteApi.valider`), mais le même effet local : retirer
   * l'entrée de la liste concernée dans `donnees` (même principe que
   * `PertesAValiderPage.tsx::valider`, pas de re-fetch complet). */
  async function executerAction<K extends keyof TrajetAValiderLecture>(
    categorie: K,
    id: string,
    action: () => Promise<unknown>,
    messageSucces: string,
  ): Promise<void> {
    setActionEnCoursId(id);
    setErreur(null);
    setMessage(null);
    try {
      await action();
      setDonnees((d) => ({
        ...d,
        [categorie]: (d[categorie] as ReadonlyArray<{ id: string }>).filter((item) => item.id !== id),
      }));
      setMessage(messageSucces);
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur.");
    } finally {
      setActionEnCoursId(null);
    }
  }

  function demanderCommentaireRejet(): string | undefined | null {
    const commentaire = window.prompt("Commentaire de rejet (optionnel) :", "");
    if (commentaire === null) return null;
    return commentaire || undefined;
  }

  const validerObservationClient = (obs: ObservationClient) =>
    executerAction(
      "observations_client",
      obs.id,
      () => clientsApi.validerObservation(obs.client_id, obs.id),
      "Observation client validée.",
    );
  const rejeterObservationClient = (obs: ObservationClient) => {
    const commentaire = demanderCommentaireRejet();
    if (commentaire === null) return;
    return executerAction(
      "observations_client",
      obs.id,
      () => clientsApi.rejeterObservation(obs.client_id, obs.id, commentaire),
      "Observation client rejetée.",
    );
  };

  const validerObservationLieu = (obs: ObservationLieu) =>
    executerAction(
      "observations_lieu",
      obs.id,
      () => lieuxApi.validerObservation(obs.lieu_id, obs.id),
      "Observation lieu validée.",
    );
  const rejeterObservationLieu = (obs: ObservationLieu) => {
    const commentaire = demanderCommentaireRejet();
    if (commentaire === null) return;
    return executerAction(
      "observations_lieu",
      obs.id,
      () => lieuxApi.rejeterObservation(obs.lieu_id, obs.id, commentaire),
      "Observation lieu rejetée.",
    );
  };

  const validerIncident = (incident: IncidentOperationnelLecture) =>
    executerAction("incidents", incident.id, () => incidentsApi.valider(incident.id), "Incident validé.");
  const rejeterIncident = (incident: IncidentOperationnelLecture) => {
    const commentaire = demanderCommentaireRejet();
    if (commentaire === null) return;
    return executerAction(
      "incidents",
      incident.id,
      () => incidentsApi.rejeter(incident.id, commentaire),
      "Incident rejeté.",
    );
  };

  const validerDeclarationPerte = (declaration: DeclarationPerteLecture) =>
    executerAction(
      "declarations_perte",
      declaration.id,
      () => declarationsPerteApi.valider(declaration.id),
      "Déclaration de perte validée : le stock a été décrémenté.",
    );
  const rejeterDeclarationPerte = (declaration: DeclarationPerteLecture) => {
    const commentaire = demanderCommentaireRejet();
    if (commentaire === null) return;
    return executerAction(
      "declarations_perte",
      declaration.id,
      () => declarationsPerteApi.rejeter(declaration.id, commentaire),
      "Déclaration de perte rejetée.",
    );
  };

  const trajetSelectionne = ressources.trajets.find((t) => t.id === trajetId);
  const totalAValider =
    donnees.observations_client.length +
    donnees.observations_lieu.length +
    donnees.incidents.length +
    donnees.declarations_perte.length;

  if (chargementRessources) return <p>Chargement...</p>;

  return (
    <div className="page-a-valider">
      <div className="page-barre">
        <h2>À valider</h2>
      </div>
      {erreur && (
        <p role="alert" className="message-erreur">
          {erreur}
        </p>
      )}
      {message && <p>{message}</p>}

      <div className="a-valider__selection">
        <button type="button" onClick={() => setScannerActif((actif) => !actif)}>
          {scannerActif ? "Fermer le scanner" : "Scanner un QR de trajet"}
        </button>
        {scannerActif && <ScannerQr onScan={selectionnerTrajet} />}

        <label>
          Sélection manuelle du trajet
          <select
            aria-label="Trajet"
            value={trajetId ?? ""}
            onChange={(e) => {
              if (e.target.value) selectionnerTrajet(e.target.value);
            }}
          >
            <option value="">— Choisir un trajet —</option>
            {ressources.trajets.map((trajet) => (
              <option key={trajet.id} value={trajet.id}>
                {trajet.nom}
              </option>
            ))}
          </select>
        </label>
      </div>

      {trajetId === null && <p>Scannez un QR de trajet ou sélectionnez-en un manuellement pour commencer.</p>}

      {trajetId !== null && chargementAValider && <p>Chargement des captures à valider...</p>}

      {trajetId !== null && !chargementAValider && (
        <div className="a-valider__resultats">
          <p>
            Trajet sélectionné : <strong>{trajetSelectionne?.nom ?? trajetId}</strong> — {totalAValider} capture
            {totalAValider > 1 ? "s" : ""} en attente.
          </p>

          <section>
            <h3>Observations client ({donnees.observations_client.length})</h3>
            <table>
              <thead>
                <tr>
                  <th>Client</th>
                  <th>Catégorie</th>
                  <th>Contexte</th>
                  <th>Texte</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {donnees.observations_client.map((obs) => (
                  <tr key={obs.id}>
                    <td>{nomClient(obs.client_id, clients)}</td>
                    <td>{LIBELLES_CATEGORIE_OBSERVATION_CLIENT[obs.categorie] ?? obs.categorie}</td>
                    <td>{obs.tache_id ? libelleTache(obs.tache_id, ressources) : "Sans tâche rattachée"}</td>
                    <td>{obs.texte}</td>
                    <td>
                      <button
                        type="button"
                        onClick={() => validerObservationClient(obs)}
                        disabled={actionEnCoursId === obs.id}
                      >
                        Valider
                      </button>
                      <button
                        type="button"
                        onClick={() => rejeterObservationClient(obs)}
                        disabled={actionEnCoursId === obs.id}
                      >
                        Rejeter
                      </button>
                    </td>
                  </tr>
                ))}
                {donnees.observations_client.length === 0 && (
                  <tr>
                    <td colSpan={5}>Aucune observation client à valider.</td>
                  </tr>
                )}
              </tbody>
            </table>
          </section>

          <section>
            <h3>Observations lieu ({donnees.observations_lieu.length})</h3>
            <table>
              <thead>
                <tr>
                  <th>Lieu</th>
                  <th>Catégorie</th>
                  <th>Contexte</th>
                  <th>Texte</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {donnees.observations_lieu.map((obs) => (
                  <tr key={obs.id}>
                    <td>{nomLieu(obs.lieu_id, ressources)}</td>
                    <td>{LIBELLES_CATEGORIE_OBSERVATION_LIEU[obs.categorie] ?? obs.categorie}</td>
                    <td>{obs.tache_id ? libelleTache(obs.tache_id, ressources) : "Sans tâche rattachée"}</td>
                    <td>{obs.texte}</td>
                    <td>
                      <button
                        type="button"
                        onClick={() => validerObservationLieu(obs)}
                        disabled={actionEnCoursId === obs.id}
                      >
                        Valider
                      </button>
                      <button
                        type="button"
                        onClick={() => rejeterObservationLieu(obs)}
                        disabled={actionEnCoursId === obs.id}
                      >
                        Rejeter
                      </button>
                    </td>
                  </tr>
                ))}
                {donnees.observations_lieu.length === 0 && (
                  <tr>
                    <td colSpan={5}>Aucune observation lieu à valider.</td>
                  </tr>
                )}
              </tbody>
            </table>
          </section>

          <section>
            <h3>Incidents opérationnels ({donnees.incidents.length})</h3>
            <table>
              <thead>
                <tr>
                  <th>Contexte</th>
                  <th>Catégorie</th>
                  <th>Coût estimé</th>
                  <th>Texte</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {donnees.incidents.map((incident) => (
                  <tr key={incident.id}>
                    <td>{contexteIncident(incident, ressources)}</td>
                    <td>{LIBELLES_CATEGORIE_INCIDENT[incident.categorie] ?? incident.categorie}</td>
                    <td>{incident.cout_estime_eur !== null ? `${incident.cout_estime_eur} €` : "—"}</td>
                    <td>{incident.texte}</td>
                    <td>
                      <button
                        type="button"
                        onClick={() => validerIncident(incident)}
                        disabled={actionEnCoursId === incident.id}
                      >
                        Valider
                      </button>
                      <button
                        type="button"
                        onClick={() => rejeterIncident(incident)}
                        disabled={actionEnCoursId === incident.id}
                      >
                        Rejeter
                      </button>
                    </td>
                  </tr>
                ))}
                {donnees.incidents.length === 0 && (
                  <tr>
                    <td colSpan={5}>Aucun incident à valider.</td>
                  </tr>
                )}
              </tbody>
            </table>
          </section>

          <section>
            <h3>Déclarations de perte ({donnees.declarations_perte.length})</h3>
            <table>
              <thead>
                <tr>
                  <th>Tâche</th>
                  <th>Produits perdus</th>
                  <th>Déclaré par</th>
                  <th>Déclaré le</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {donnees.declarations_perte.map((declaration) => (
                  <tr key={declaration.id}>
                    <td>{libelleTache(declaration.tache_id, ressources)}</td>
                    <td>
                      {declaration.lignes
                        .map((ligne) => `${nomProduit(ligne.produit_id, ressources.produits)} ×${ligne.quantite_perdue}`)
                        .join(", ")}
                    </td>
                    <td>{libelleDeclarant(declaration.declare_par_id)}</td>
                    <td>{new Date(declaration.declare_le).toLocaleString("fr-FR")}</td>
                    <td>
                      <button
                        type="button"
                        onClick={() => validerDeclarationPerte(declaration)}
                        disabled={actionEnCoursId === declaration.id}
                      >
                        Valider
                      </button>
                      <button
                        type="button"
                        onClick={() => rejeterDeclarationPerte(declaration)}
                        disabled={actionEnCoursId === declaration.id}
                      >
                        Rejeter
                      </button>
                    </td>
                  </tr>
                ))}
                {donnees.declarations_perte.length === 0 && (
                  <tr>
                    <td colSpan={5}>Aucune déclaration de perte à valider.</td>
                  </tr>
                )}
              </tbody>
            </table>
          </section>
        </div>
      )}
    </div>
  );
}
