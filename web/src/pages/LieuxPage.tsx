import { createColumnHelper, flexRender, getCoreRowModel, useReactTable } from "@tanstack/react-table";
import { Fragment, useCallback, useEffect, useMemo, useState } from "react";
import { ApiError } from "../api/client";
import { clientsApi } from "../api/clients";
import { lieuxApi } from "../api/lieux";
import {
  CategorieObservationLieu,
  type Client,
  type Lieu,
  type LieuEcriture,
  type ObservationLieu,
  type ObservationLieuEcriture,
} from "../api/types";

const LIEU_VIDE: LieuEcriture = {
  nom: "",
  adresse: null,
  latitude: null,
  longitude: null,
  client_id: null,
  hauteur_quai_cm: null,
  horaire_livraison_debut: null,
  horaire_livraison_fin: null,
  tonnage_max_kg: null,
  gabarit_max_hauteur_cm: null,
  gabarit_max_largeur_cm: null,
  type_restriction_circulation: null,
  zone_faible_emission: null,
};

function aujourdhui(): string {
  return new Date().toISOString().slice(0, 10);
}

const OBSERVATION_VIDE: ObservationLieuEcriture = {
  categorie: CategorieObservationLieu.AUTRE,
  constate_le: aujourdhui(),
  texte: "",
  mission_id: null,
  // Voir `ClientsPage.tsx::OBSERVATION_VIDE.tache_id`.
  tache_id: null,
};

const LIBELLES_CATEGORIE_OBSERVATION: Record<CategorieObservationLieu, string> = {
  [CategorieObservationLieu.QUALITE]: "Qualité",
  [CategorieObservationLieu.DEFAUT]: "Défaut",
  [CategorieObservationLieu.AUTRE]: "Autre",
};

// Champs scalaires exposés dans la grille — `latitude`/`longitude` omis (pas de sélecteur
// carte dans cette phase, même précédent que `essieux`/`contraintes` de CamionsPage en
// phase 35 : un champ existant peut rester hors grille sans être un blocage).
type ChampTexteNullable = "adresse" | "type_restriction_circulation";
type ChampHoraireNullable = "horaire_livraison_debut" | "horaire_livraison_fin";
type ChampNumeriqueNullable = "hauteur_quai_cm" | "tonnage_max_kg" | "gabarit_max_hauteur_cm" | "gabarit_max_largeur_cm";

const COLONNES_TEXTE: { champ: ChampTexteNullable; libelle: string }[] = [
  { champ: "adresse", libelle: "Adresse" },
  { champ: "type_restriction_circulation", libelle: "Restriction circulation" },
];

const COLONNES_HORAIRES: { champ: ChampHoraireNullable; libelle: string }[] = [
  { champ: "horaire_livraison_debut", libelle: "Livraison à partir de" },
  { champ: "horaire_livraison_fin", libelle: "Livraison jusqu'à" },
];

const COLONNES_NUMERIQUES: { champ: ChampNumeriqueNullable; libelle: string }[] = [
  { champ: "hauteur_quai_cm", libelle: "Hauteur quai (cm)" },
  { champ: "tonnage_max_kg", libelle: "Tonnage max (kg)" },
  { champ: "gabarit_max_hauteur_cm", libelle: "Gabarit hauteur max (cm)" },
  { champ: "gabarit_max_largeur_cm", libelle: "Gabarit largeur max (cm)" },
];

function PanneauObservationsLieu({ lieu }: { lieu: Lieu }) {
  const [observations, setObservations] = useState<ObservationLieu[]>([]);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState<string | null>(null);
  const [nouvelleObservation, setNouvelleObservation] = useState<ObservationLieuEcriture>(OBSERVATION_VIDE);

  const charger = useCallback(() => {
    setChargement(true);
    lieuxApi
      .listerObservations(lieu.id)
      .then(setObservations)
      .catch((exc: unknown) =>
        setErreur(exc instanceof ApiError ? exc.message : "Impossible de charger les observations."),
      )
      .finally(() => setChargement(false));
  }, [lieu.id]);

  useEffect(() => charger(), [charger]);

  async function ajouterObservation(): Promise<void> {
    try {
      const creee = await lieuxApi.creerObservation(lieu.id, nouvelleObservation);
      setObservations((precedentes) => [creee, ...precedentes]);
      setNouvelleObservation(OBSERVATION_VIDE);
      setErreur(null);
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur d'enregistrement de l'observation.");
    }
  }

  if (chargement) return <p>Chargement des observations...</p>;

  return (
    <div className="panneau-details">
      {erreur && (
        <p role="alert" className="message-erreur">
          {erreur}
        </p>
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
                categorie: e.target.value as CategorieObservationLieu,
              }))
            }
          >
            {Object.values(CategorieObservationLieu).map((valeur) => (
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
              [{obs.constate_le}] {LIBELLES_CATEGORIE_OBSERVATION[obs.categorie]} — {obs.texte}
            </li>
          ))}
          {observations.length === 0 && <li>Aucune observation pour l'instant.</li>}
        </ul>
      </div>
    </div>
  );
}

const colonnes = createColumnHelper<Lieu>();

export function LieuxPage() {
  const [lieux, setLieux] = useState<Lieu[]>([]);
  const [clients, setClients] = useState<Client[]>([]);
  const [corbeille, setCorbeille] = useState(false);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState<string | null>(null);
  const [ligneEnEdition, setLigneEnEdition] = useState<string | null>(null);
  const [creationEnCours, setCreationEnCours] = useState(false);
  const [brouillon, setBrouillon] = useState<LieuEcriture>(LIEU_VIDE);
  const [ligneDetailOuverte, setLigneDetailOuverte] = useState<string | null>(null);

  const charger = useCallback((vueCorbeille: boolean) => {
    setChargement(true);
    Promise.all([lieuxApi.lister(vueCorbeille), clientsApi.lister()])
      .then(([lieuxCharges, clientsCharges]) => {
        setLieux(lieuxCharges);
        setClients(clientsCharges);
      })
      .catch((exc: unknown) =>
        setErreur(exc instanceof ApiError ? exc.message : "Impossible de charger les lieux."),
      )
      .finally(() => setChargement(false));
  }, []);

  useEffect(() => charger(corbeille), [charger, corbeille]);

  function nomClient(id: string | null): string {
    if (!id) return "—";
    return clients.find((c) => c.id === id)?.nom ?? "(client inconnu)";
  }

  function basculerCorbeille(): void {
    setLigneEnEdition(null);
    setCreationEnCours(false);
    setLigneDetailOuverte(null);
    setCorbeille((v) => !v);
  }

  function demarrerEdition(lieu: Lieu): void {
    setCreationEnCours(false);
    setLigneEnEdition(lieu.id);
    setBrouillon(lieu);
    setErreur(null);
  }

  function demarrerCreation(): void {
    setLigneEnEdition(null);
    setCreationEnCours(true);
    setBrouillon(LIEU_VIDE);
    setErreur(null);
  }

  function annuler(): void {
    setLigneEnEdition(null);
    setCreationEnCours(false);
  }

  function basculerDetails(lieu: Lieu): void {
    setLigneDetailOuverte((precedent) => (precedent === lieu.id ? null : lieu.id));
  }

  async function enregistrer(): Promise<void> {
    try {
      if (creationEnCours) {
        const cree = await lieuxApi.creer(brouillon);
        setLieux((precedents) => [...precedents, cree].sort((a, b) => a.nom.localeCompare(b.nom)));
        setCreationEnCours(false);
      } else if (ligneEnEdition) {
        const modifie = await lieuxApi.modifier(ligneEnEdition, brouillon);
        setLieux((precedents) => precedents.map((l) => (l.id === modifie.id ? modifie : l)));
        setLigneEnEdition(null);
      }
      setErreur(null);
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur d'enregistrement.");
    }
  }

  async function mettreALaCorbeille(lieu: Lieu): Promise<void> {
    if (!window.confirm(`Mettre le lieu "${lieu.nom}" à la corbeille ?`)) return;
    try {
      await lieuxApi.mettreALaCorbeille(lieu.id);
      setLieux((precedents) => precedents.filter((l) => l.id !== lieu.id));
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de suppression.");
    }
  }

  async function restaurer(lieu: Lieu): Promise<void> {
    try {
      await lieuxApi.restaurer(lieu.id);
      setLieux((precedents) => precedents.filter((l) => l.id !== lieu.id));
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de restauration.");
    }
  }

  const colonnesTable = useMemo(
    () => [
      colonnes.accessor("nom", {
        header: "Nom",
        cell: (info) => {
          const lieu = info.row.original;
          if (lieu.id === ligneEnEdition) {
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
      colonnes.accessor("client_id", {
        header: "Client",
        cell: (info) => {
          const lieu = info.row.original;
          if (lieu.id === ligneEnEdition) {
            return (
              <select
                aria-label="Client"
                value={brouillon.client_id ?? ""}
                onChange={(e) => setBrouillon((b) => ({ ...b, client_id: e.target.value || null }))}
              >
                <option value="">— aucun —</option>
                {clients.map((client) => (
                  <option key={client.id} value={client.id}>
                    {client.nom}
                  </option>
                ))}
              </select>
            );
          }
          return nomClient(info.getValue());
        },
      }),
      ...COLONNES_TEXTE.map(({ champ, libelle }) =>
        colonnes.accessor(champ, {
          header: libelle,
          cell: (info) => {
            const lieu = info.row.original;
            if (lieu.id === ligneEnEdition) {
              return (
                <input
                  aria-label={libelle}
                  value={brouillon[champ] ?? ""}
                  onChange={(e) => setBrouillon((b) => ({ ...b, [champ]: e.target.value || null }))}
                />
              );
            }
            return info.getValue() ?? "—";
          },
        }),
      ),
      ...COLONNES_HORAIRES.map(({ champ, libelle }) =>
        colonnes.accessor(champ, {
          header: libelle,
          cell: (info) => {
            const lieu = info.row.original;
            if (lieu.id === ligneEnEdition) {
              return (
                <input
                  aria-label={libelle}
                  type="time"
                  value={brouillon[champ] ?? ""}
                  onChange={(e) => setBrouillon((b) => ({ ...b, [champ]: e.target.value || null }))}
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
            const lieu = info.row.original;
            if (lieu.id === ligneEnEdition) {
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
      colonnes.accessor("zone_faible_emission", {
        header: "ZFE",
        cell: (info) => {
          const lieu = info.row.original;
          if (lieu.id === ligneEnEdition) {
            return (
              <select
                aria-label="ZFE"
                value={brouillon.zone_faible_emission === null ? "" : String(brouillon.zone_faible_emission)}
                onChange={(e) =>
                  setBrouillon((b) => ({
                    ...b,
                    zone_faible_emission: e.target.value === "" ? null : e.target.value === "true",
                  }))
                }
              >
                <option value="">— inconnu —</option>
                <option value="true">Oui</option>
                <option value="false">Non</option>
              </select>
            );
          }
          const valeur = info.getValue();
          return valeur === null ? "—" : valeur ? "Oui" : "Non";
        },
      }),
      colonnes.display({
        id: "actions",
        header: "Actions",
        cell: (info) => {
          const lieu = info.row.original;
          if (lieu.id === ligneEnEdition) {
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
              <button type="button" onClick={() => restaurer(lieu)}>
                Restaurer
              </button>
            );
          }
          return (
            <>
              <button type="button" onClick={() => basculerDetails(lieu)}>
                {ligneDetailOuverte === lieu.id ? "Fermer" : "Observations"}
              </button>
              <button type="button" onClick={() => demarrerEdition(lieu)}>
                Modifier
              </button>
              <button type="button" onClick={() => mettreALaCorbeille(lieu)}>
                Supprimer
              </button>
            </>
          );
        },
      }),
    ],
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [ligneEnEdition, brouillon, corbeille, ligneDetailOuverte, clients],
  );

  const table = useReactTable({
    data: lieux,
    columns: colonnesTable,
    getCoreRowModel: getCoreRowModel(),
    getRowId: (lieu) => lieu.id,
  });

  if (chargement) return <p>Chargement des lieux...</p>;

  const nombreColonnes =
    2 + COLONNES_TEXTE.length + COLONNES_HORAIRES.length + COLONNES_NUMERIQUES.length + 2;

  return (
    <div className="page-lieux">
      <div className="page-barre">
        <h2>Lieux</h2>
        <div>
          <button type="button" onClick={basculerCorbeille}>
            {corbeille ? "Voir les lieux actifs" : "Voir la corbeille"}
          </button>
          {!corbeille && (
            <button type="button" onClick={demarrerCreation} disabled={creationEnCours}>
              Nouveau lieu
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
              <td>
                <select
                  aria-label="Client"
                  value={brouillon.client_id ?? ""}
                  onChange={(e) => setBrouillon((b) => ({ ...b, client_id: e.target.value || null }))}
                >
                  <option value="">— aucun —</option>
                  {clients.map((client) => (
                    <option key={client.id} value={client.id}>
                      {client.nom}
                    </option>
                  ))}
                </select>
              </td>
              {COLONNES_TEXTE.map(({ champ, libelle }) => (
                <td key={champ}>
                  <input
                    aria-label={libelle}
                    value={brouillon[champ] ?? ""}
                    onChange={(e) => setBrouillon((b) => ({ ...b, [champ]: e.target.value || null }))}
                  />
                </td>
              ))}
              {COLONNES_HORAIRES.map(({ champ, libelle }) => (
                <td key={champ}>
                  <input
                    aria-label={libelle}
                    type="time"
                    value={brouillon[champ] ?? ""}
                    onChange={(e) => setBrouillon((b) => ({ ...b, [champ]: e.target.value || null }))}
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
              <td>
                <select
                  aria-label="ZFE"
                  value={brouillon.zone_faible_emission === null ? "" : String(brouillon.zone_faible_emission)}
                  onChange={(e) =>
                    setBrouillon((b) => ({
                      ...b,
                      zone_faible_emission: e.target.value === "" ? null : e.target.value === "true",
                    }))
                  }
                >
                  <option value="">— inconnu —</option>
                  <option value="true">Oui</option>
                  <option value="false">Non</option>
                </select>
              </td>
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
                    <PanneauObservationsLieu lieu={ligne.original} />
                  </td>
                </tr>
              )}
            </Fragment>
          ))}
          {lieux.length === 0 && !creationEnCours && (
            <tr>
              <td colSpan={nombreColonnes}>{corbeille ? "Corbeille vide." : "Aucun lieu pour l'instant."}</td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
