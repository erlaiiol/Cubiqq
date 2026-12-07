import { createColumnHelper, flexRender, getCoreRowModel, useReactTable } from "@tanstack/react-table";
import { Fragment, useCallback, useEffect, useMemo, useState } from "react";
import { clientsApi } from "../api/clients";
import { ApiError } from "../api/client";
import {
  CategorieObservationClient,
  StatutRelationClient,
  type Client,
  type ClientEcriture,
  type HistoriqueClient,
  type ObservationClient,
  type ObservationClientEcriture,
} from "../api/types";

const CLIENT_VIDE: ClientEcriture = {
  nom: "",
  contact_nom: null,
  contact_telephone: null,
  delai_paiement_jours: null,
  remise_pourcentage: null,
  tarif_negocie_note: null,
};

function aujourdhui(): string {
  return new Date().toISOString().slice(0, 10);
}

const OBSERVATION_VIDE: ObservationClientEcriture = {
  categorie: CategorieObservationClient.AUTRE,
  score: null,
  constate_le: aujourdhui(),
  texte: "",
  mission_id: null,
  // Une saisie manager directe ici n'est jamais rattachée à une tâche terrain (voir
  // docs/phase/phase-41-capture-terrain-validation-qr.md) — seul le nouvel endpoint de saisie
  // terrain `EMPLOYE` renseigne ce champ automatiquement.
  tache_id: null,
  employe_id: null,
};

const LIBELLES_STATUT_RELATION: Record<StatutRelationClient, string> = {
  [StatutRelationClient.BONNE]: "Bonne",
  [StatutRelationClient.NEUTRE]: "Neutre",
  [StatutRelationClient.DIFFICILE]: "Difficile",
  [StatutRelationClient.A_RISQUE]: "À risque",
};

const LIBELLES_CATEGORIE_OBSERVATION: Record<CategorieObservationClient, string> = {
  [CategorieObservationClient.QUALITE]: "Qualité",
  [CategorieObservationClient.DEFAUT]: "Défaut",
  [CategorieObservationClient.COMPORTEMENT]: "Comportement",
  [CategorieObservationClient.AUTRE]: "Autre",
};

type ChampTexteNullable = "contact_nom" | "contact_telephone" | "tarif_negocie_note";
type ChampNumeriqueNullable = "delai_paiement_jours" | "remise_pourcentage";

const COLONNES_TEXTE: { champ: ChampTexteNullable; libelle: string }[] = [
  { champ: "contact_nom", libelle: "Contact" },
  { champ: "contact_telephone", libelle: "Téléphone" },
  { champ: "tarif_negocie_note", libelle: "Tarif négocié" },
];

const COLONNES_NUMERIQUES: { champ: ChampNumeriqueNullable; libelle: string }[] = [
  { champ: "delai_paiement_jours", libelle: "Délai paiement (j)" },
  { champ: "remise_pourcentage", libelle: "Remise (%)" },
];

function PanneauDetailsClient({
  client,
  onStatutChange,
}: {
  client: Client;
  onStatutChange: (statut: StatutRelationClient | null) => Promise<void>;
}) {
  const [historique, setHistorique] = useState<HistoriqueClient | null>(null);
  const [observations, setObservations] = useState<ObservationClient[]>([]);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState<string | null>(null);
  const [nouvelleObservation, setNouvelleObservation] = useState<ObservationClientEcriture>(OBSERVATION_VIDE);

  const charger = useCallback(() => {
    setChargement(true);
    Promise.all([clientsApi.historique(client.id), clientsApi.listerObservations(client.id)])
      .then(([h, obs]) => {
        setHistorique(h);
        setObservations(obs);
      })
      .catch((exc: unknown) =>
        setErreur(exc instanceof ApiError ? exc.message : "Impossible de charger les détails."),
      )
      .finally(() => setChargement(false));
  }, [client.id]);

  useEffect(() => charger(), [charger]);

  async function ajouterObservation(): Promise<void> {
    try {
      const creee = await clientsApi.creerObservation(client.id, nouvelleObservation);
      setObservations((precedentes) => [creee, ...precedentes]);
      setNouvelleObservation(OBSERVATION_VIDE);
      setErreur(null);
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur d'enregistrement de l'observation.");
    }
  }

  if (chargement) return <p>Chargement des détails...</p>;

  return (
    <div className="panneau-details">
      {erreur && (
        <p role="alert" className="message-erreur">
          {erreur}
        </p>
      )}
      <div className="panneau-details__section">
        <label>
          Statut de la relation :
          <select
            aria-label="Statut de la relation"
            value={client.statut_relation ?? ""}
            onChange={(e) => onStatutChange((e.target.value || null) as StatutRelationClient | null)}
          >
            <option value="">— non renseigné —</option>
            {Object.values(StatutRelationClient).map((valeur) => (
              <option key={valeur} value={valeur}>
                {LIBELLES_STATUT_RELATION[valeur]}
              </option>
            ))}
          </select>
        </label>
      </div>
      {historique && (
        <div className="panneau-details__section">
          <h4>Historique</h4>
          <ul>
            <li>Valeur totale livrée : {historique.valeur_totale_eur.toFixed(2)} €</li>
            <li>Nombre de livraisons : {historique.nb_livraisons}</li>
            <li>
              6 derniers mois : {historique.valeur_six_derniers_mois_eur.toFixed(2)} € (contre{" "}
              {historique.valeur_six_mois_precedents_eur.toFixed(2)} € les 6 mois précédents)
            </li>
            <li>
              Marge totale :{" "}
              {historique.marge_totale_eur !== null ? `${historique.marge_totale_eur.toFixed(2)} €` : "—"}
            </li>
          </ul>
          {historique.employes_rencontres.length > 0 && (
            <>
              <h4>Employés rencontrés</h4>
              <ul>
                {historique.employes_rencontres.map((e) => (
                  <li key={e.employe_id}>
                    {e.employe_nom} ({e.nb_taches} tâche(s))
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>
      )}
      <div className="panneau-details__section">
        <h4>Journal d'observations</h4>
        <div className="editeur-capacites__ligne">
          <select
            aria-label="Catégorie de l'observation"
            value={nouvelleObservation.categorie}
            onChange={(e) =>
              setNouvelleObservation((o) => ({
                ...o,
                categorie: e.target.value as CategorieObservationClient,
              }))
            }
          >
            {Object.values(CategorieObservationClient).map((valeur) => (
              <option key={valeur} value={valeur}>
                {LIBELLES_CATEGORIE_OBSERVATION[valeur]}
              </option>
            ))}
          </select>
          <input
            aria-label="Date du constat"
            type="date"
            value={nouvelleObservation.constate_le}
            onChange={(e) => setNouvelleObservation((o) => ({ ...o, constate_le: e.target.value }))}
          />
          <input
            aria-label="Score (1-5)"
            type="number"
            min={1}
            max={5}
            value={nouvelleObservation.score ?? ""}
            onChange={(e) =>
              setNouvelleObservation((o) => ({
                ...o,
                score: e.target.value === "" ? null : Number(e.target.value),
              }))
            }
          />
          <input
            aria-label="Texte de l'observation"
            value={nouvelleObservation.texte}
            onChange={(e) => setNouvelleObservation((o) => ({ ...o, texte: e.target.value }))}
          />
          <button type="button" onClick={ajouterObservation} disabled={nouvelleObservation.texte.length === 0}>
            Ajouter
          </button>
        </div>
        <ul>
          {observations.map((obs) => (
            <li key={obs.id}>
              [{obs.constate_le}] {LIBELLES_CATEGORIE_OBSERVATION[obs.categorie]}
              {obs.score !== null ? ` (${obs.score}/5)` : ""} — {obs.texte}
            </li>
          ))}
          {observations.length === 0 && <li>Aucune observation pour l'instant.</li>}
        </ul>
      </div>
    </div>
  );
}

const colonnes = createColumnHelper<Client>();

export function ClientsPage() {
  const [clients, setClients] = useState<Client[]>([]);
  const [corbeille, setCorbeille] = useState(false);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState<string | null>(null);
  const [ligneEnEdition, setLigneEnEdition] = useState<string | null>(null);
  const [creationEnCours, setCreationEnCours] = useState(false);
  const [brouillon, setBrouillon] = useState<ClientEcriture>(CLIENT_VIDE);
  const [ligneDetailOuverte, setLigneDetailOuverte] = useState<string | null>(null);

  const charger = useCallback((vueCorbeille: boolean) => {
    setChargement(true);
    clientsApi
      .lister(vueCorbeille)
      .then(setClients)
      .catch((exc: unknown) =>
        setErreur(exc instanceof ApiError ? exc.message : "Impossible de charger les clients."),
      )
      .finally(() => setChargement(false));
  }, []);

  useEffect(() => charger(corbeille), [charger, corbeille]);

  function basculerCorbeille(): void {
    setLigneEnEdition(null);
    setCreationEnCours(false);
    setLigneDetailOuverte(null);
    setCorbeille((v) => !v);
  }

  function demarrerEdition(client: Client): void {
    setCreationEnCours(false);
    setLigneEnEdition(client.id);
    setBrouillon(client);
    setErreur(null);
  }

  function demarrerCreation(): void {
    setLigneEnEdition(null);
    setCreationEnCours(true);
    setBrouillon(CLIENT_VIDE);
    setErreur(null);
  }

  function annuler(): void {
    setLigneEnEdition(null);
    setCreationEnCours(false);
  }

  function basculerDetails(client: Client): void {
    setLigneDetailOuverte((precedent) => (precedent === client.id ? null : client.id));
  }

  async function enregistrer(): Promise<void> {
    try {
      if (creationEnCours) {
        const cree = await clientsApi.creer(brouillon);
        setClients((precedents) => [...precedents, cree].sort((a, b) => a.nom.localeCompare(b.nom)));
        setCreationEnCours(false);
      } else if (ligneEnEdition) {
        const modifie = await clientsApi.modifier(ligneEnEdition, brouillon);
        setClients((precedents) => precedents.map((c) => (c.id === modifie.id ? modifie : c)));
        setLigneEnEdition(null);
      }
      setErreur(null);
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur d'enregistrement.");
    }
  }

  async function mettreALaCorbeille(client: Client): Promise<void> {
    if (!window.confirm(`Mettre le client "${client.nom}" à la corbeille ?`)) return;
    try {
      await clientsApi.mettreALaCorbeille(client.id);
      setClients((precedents) => precedents.filter((c) => c.id !== client.id));
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de suppression.");
    }
  }

  async function restaurer(client: Client): Promise<void> {
    try {
      await clientsApi.restaurer(client.id);
      setClients((precedents) => precedents.filter((c) => c.id !== client.id));
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de restauration.");
    }
  }

  async function ajusterStatutRelation(client: Client, statut: StatutRelationClient | null): Promise<void> {
    try {
      const modifie = await clientsApi.ajusterStatutRelation(client.id, statut);
      setClients((precedents) => precedents.map((c) => (c.id === modifie.id ? modifie : c)));
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur d'ajustement du statut.");
    }
  }

  const colonnesTable = useMemo(
    () => [
      colonnes.accessor("nom", {
        header: "Nom",
        cell: (info) => {
          const client = info.row.original;
          if (client.id === ligneEnEdition) {
            return (
              <input
                aria-label="Nom"
                value={brouillon.nom}
                onChange={(e) => setBrouillon((b) => ({ ...b, nom: e.target.value }))}
              />
            );
          }
          return info.getValue();
        },
      }),
      ...COLONNES_TEXTE.map(({ champ, libelle }) =>
        colonnes.accessor(champ, {
          header: libelle,
          cell: (info) => {
            const client = info.row.original;
            if (client.id === ligneEnEdition) {
              return (
                <input
                  aria-label={libelle}
                  value={brouillon[champ] ?? ""}
                  onChange={(e) =>
                    setBrouillon((b) => ({ ...b, [champ]: e.target.value || null }))
                  }
                />
              );
            }
            return info.getValue() ?? "—";
          },
        }),
      ),
      ...COLONNES_NUMERIQUES.map(({ champ, libelle }) =>
        colonnes.accessor(champ, {
          header: libelle,
          cell: (info) => {
            const client = info.row.original;
            if (client.id === ligneEnEdition) {
              return (
                <input
                  aria-label={libelle}
                  type="number"
                  value={brouillon[champ] ?? ""}
                  onChange={(e) =>
                    setBrouillon((b) => ({
                      ...b,
                      [champ]: e.target.value === "" ? null : Number(e.target.value),
                    }))
                  }
                />
              );
            }
            return info.getValue() ?? "—";
          },
        }),
      ),
      colonnes.accessor("statut_relation", {
        header: "Relation",
        cell: (info) => {
          const valeur = info.getValue();
          return valeur ? LIBELLES_STATUT_RELATION[valeur] : "—";
        },
      }),
      colonnes.display({
        id: "actions",
        header: "Actions",
        cell: (info) => {
          const client = info.row.original;
          if (client.id === ligneEnEdition) {
            return (
              <>
                <button type="button" onClick={enregistrer}>
                  Enregistrer
                </button>
                <button type="button" onClick={annuler}>
                  Annuler
                </button>
              </>
            );
          }
          if (corbeille) {
            return (
              <button type="button" onClick={() => restaurer(client)}>
                Restaurer
              </button>
            );
          }
          return (
            <>
              <button type="button" onClick={() => basculerDetails(client)}>
                {ligneDetailOuverte === client.id ? "Fermer" : "Détails"}
              </button>
              <button type="button" onClick={() => demarrerEdition(client)}>
                Modifier
              </button>
              <button type="button" onClick={() => mettreALaCorbeille(client)}>
                Supprimer
              </button>
            </>
          );
        },
      }),
    ],
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [ligneEnEdition, brouillon, corbeille, ligneDetailOuverte],
  );

  const table = useReactTable({
    data: clients,
    columns: colonnesTable,
    getCoreRowModel: getCoreRowModel(),
    getRowId: (client) => client.id,
  });

  if (chargement) return <p>Chargement des clients...</p>;

  const nombreColonnes = COLONNES_TEXTE.length + COLONNES_NUMERIQUES.length + 3;

  return (
    <div className="page-clients">
      <div className="page-barre">
        <h2>Clients</h2>
        <div>
          <button type="button" onClick={basculerCorbeille}>
            {corbeille ? "Voir les clients actifs" : "Voir la corbeille"}
          </button>
          {!corbeille && (
            <button type="button" onClick={demarrerCreation} disabled={creationEnCours}>
              Nouveau client
            </button>
          )}
        </div>
      </div>
      {erreur && (
        <p role="alert" className="message-erreur">
          {erreur}
        </p>
      )}
      <table>
        <thead>
          {table.getHeaderGroups().map((groupe) => (
            <tr key={groupe.id}>
              {groupe.headers.map((entete) => (
                <th key={entete.id}>{flexRender(entete.column.columnDef.header, entete.getContext())}</th>
              ))}
            </tr>
          ))}
        </thead>
        <tbody>
          {creationEnCours && (
            <tr>
              <td>
                <input
                  aria-label="Nom"
                  value={brouillon.nom}
                  onChange={(e) => setBrouillon((b) => ({ ...b, nom: e.target.value }))}
                />
              </td>
              {COLONNES_TEXTE.map(({ champ, libelle }) => (
                <td key={champ}>
                  <input
                    aria-label={libelle}
                    value={brouillon[champ] ?? ""}
                    onChange={(e) =>
                      setBrouillon((b) => ({ ...b, [champ]: e.target.value || null }))
                    }
                  />
                </td>
              ))}
              {COLONNES_NUMERIQUES.map(({ champ, libelle }) => (
                <td key={champ}>
                  <input
                    aria-label={libelle}
                    type="number"
                    value={brouillon[champ] ?? ""}
                    onChange={(e) =>
                      setBrouillon((b) => ({
                        ...b,
                        [champ]: e.target.value === "" ? null : Number(e.target.value),
                      }))
                    }
                  />
                </td>
              ))}
              <td>—</td>
              <td>
                <button type="button" onClick={enregistrer}>
                  Enregistrer
                </button>
                <button type="button" onClick={annuler}>
                  Annuler
                </button>
              </td>
            </tr>
          )}
          {table.getRowModel().rows.map((ligne) => (
            <Fragment key={ligne.id}>
              <tr>
                {ligne.getVisibleCells().map((cellule) => (
                  <td key={cellule.id}>{flexRender(cellule.column.columnDef.cell, cellule.getContext())}</td>
                ))}
              </tr>
              {ligneDetailOuverte === ligne.original.id && (
                <tr>
                  <td colSpan={nombreColonnes}>
                    <PanneauDetailsClient
                      client={ligne.original}
                      onStatutChange={(statut) => ajusterStatutRelation(ligne.original, statut)}
                    />
                  </td>
                </tr>
              )}
            </Fragment>
          ))}
          {clients.length === 0 && !creationEnCours && (
            <tr>
              <td colSpan={nombreColonnes}>{corbeille ? "Corbeille vide." : "Aucun client pour l'instant."}</td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
