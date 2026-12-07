import { createColumnHelper, flexRender, getCoreRowModel, useReactTable } from "@tanstack/react-table";
import { useEffect, useMemo, useState } from "react";
import { camionsApi } from "../api/camions";
import { ApiError } from "../api/client";
import { StatutCamion, type Camion, type CamionEcriture } from "../api/types";

const CAMION_VIDE: CamionEcriture = {
  nom: "",
  longueur_int_cm: 0,
  largeur_int_cm: 0,
  hauteur_int_cm: 0,
  largeur_porte_cm: 0,
  hauteur_porte_cm: 0,
  poids_max_kg: 0,
  statut: StatutCamion.EN_SERVICE,
  contraintes: [],
  contraintes_essieux: [],
  essieux: [],
  volume_utile_m3: null,
  cout_par_km_eur: null,
  cout_fixe_journalier_eur: null,
};

const LIBELLES_STATUT: Record<StatutCamion, string> = {
  [StatutCamion.EN_SERVICE]: "En service",
  [StatutCamion.EN_MAINTENANCE]: "En maintenance",
  [StatutCamion.HORS_SERVICE]: "Hors service",
};

type ChampNumerique =
  | "longueur_int_cm"
  | "largeur_int_cm"
  | "hauteur_int_cm"
  | "largeur_porte_cm"
  | "hauteur_porte_cm"
  | "poids_max_kg";

const COLONNES_NUMERIQUES: { champ: ChampNumerique; libelle: string }[] = [
  { champ: "longueur_int_cm", libelle: "Longueur int. (cm)" },
  { champ: "largeur_int_cm", libelle: "Largeur int. (cm)" },
  { champ: "hauteur_int_cm", libelle: "Hauteur int. (cm)" },
  { champ: "largeur_porte_cm", libelle: "Largeur porte (cm)" },
  { champ: "hauteur_porte_cm", libelle: "Hauteur porte (cm)" },
  { champ: "poids_max_kg", libelle: "Poids max (kg)" },
];

const colonnes = createColumnHelper<Camion>();

export function CamionsPage() {
  const [camions, setCamions] = useState<Camion[]>([]);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState<string | null>(null);
  const [ligneEnEdition, setLigneEnEdition] = useState<string | null>(null);
  const [creationEnCours, setCreationEnCours] = useState(false);
  const [brouillon, setBrouillon] = useState<CamionEcriture>(CAMION_VIDE);

  useEffect(() => {
    camionsApi
      .lister()
      .then(setCamions)
      .catch((exc: unknown) =>
        setErreur(exc instanceof ApiError ? exc.message : "Impossible de charger les camions."),
      )
      .finally(() => setChargement(false));
  }, []);

  function demarrerEdition(camion: Camion): void {
    setCreationEnCours(false);
    setLigneEnEdition(camion.id);
    setBrouillon(camion);
    setErreur(null);
  }

  function demarrerCreation(): void {
    setLigneEnEdition(null);
    setCreationEnCours(true);
    setBrouillon(CAMION_VIDE);
    setErreur(null);
  }

  function annuler(): void {
    setLigneEnEdition(null);
    setCreationEnCours(false);
  }

  async function enregistrer(): Promise<void> {
    try {
      if (creationEnCours) {
        const cree = await camionsApi.creer(brouillon);
        setCamions((precedents) => [...precedents, cree].sort((a, b) => a.nom.localeCompare(b.nom)));
        setCreationEnCours(false);
      } else if (ligneEnEdition) {
        const modifie = await camionsApi.modifier(ligneEnEdition, brouillon);
        setCamions((precedents) => precedents.map((c) => (c.id === modifie.id ? modifie : c)));
        setLigneEnEdition(null);
      }
      setErreur(null);
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur d'enregistrement.");
    }
  }

  async function supprimer(camion: Camion): Promise<void> {
    if (!window.confirm(`Supprimer le camion "${camion.nom}" ?`)) return;
    try {
      await camionsApi.supprimer(camion.id);
      setCamions((precedents) => precedents.filter((c) => c.id !== camion.id));
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de suppression.");
    }
  }

  const colonnesTable = useMemo(
    () => [
      colonnes.accessor("nom", {
        header: "Nom",
        cell: (info) => {
          const camion = info.row.original;
          if (camion.id === ligneEnEdition) {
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
      ...COLONNES_NUMERIQUES.map(({ champ, libelle }) =>
        colonnes.accessor(champ, {
          header: libelle,
          cell: (info) => {
            const camion = info.row.original;
            if (camion.id === ligneEnEdition) {
              return (
                <input
                  aria-label={libelle}
                  type="number"
                  value={brouillon[champ]}
                  onChange={(e) =>
                    setBrouillon((b) => ({ ...b, [champ]: Number(e.target.value) }))
                  }
                />
              );
            }
            return info.getValue();
          },
        }),
      ),
      colonnes.accessor("statut", {
        header: "Statut",
        cell: (info) => {
          const camion = info.row.original;
          if (camion.id === ligneEnEdition) {
            return (
              <select
                aria-label="Statut"
                value={brouillon.statut}
                onChange={(e) =>
                  setBrouillon((b) => ({ ...b, statut: e.target.value as StatutCamion }))
                }
              >
                {Object.values(StatutCamion).map((valeur) => (
                  <option key={valeur} value={valeur}>
                    {LIBELLES_STATUT[valeur]}
                  </option>
                ))}
              </select>
            );
          }
          return LIBELLES_STATUT[info.getValue()];
        },
      }),
      colonnes.display({
        id: "actions",
        header: "Actions",
        cell: (info) => {
          const camion = info.row.original;
          if (camion.id === ligneEnEdition) {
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
          return (
            <>
              <button type="button" onClick={() => demarrerEdition(camion)}>
                Modifier
              </button>
              <button type="button" onClick={() => supprimer(camion)}>
                Supprimer
              </button>
            </>
          );
        },
      }),
    ],
    // `brouillon`/`ligneEnEdition` conditionnent le rendu (input vs texte) de chaque
    // cellule — doivent redéclencher `useReactTable` pour rester synchronisés avec la saisie.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [ligneEnEdition, brouillon],
  );

  const table = useReactTable({
    data: camions,
    columns: colonnesTable,
    getCoreRowModel: getCoreRowModel(),
    getRowId: (camion) => camion.id,
  });

  if (chargement) return <p>Chargement des camions...</p>;

  return (
    <div className="page-camions">
      <div className="page-barre">
        <h2>Camions</h2>
        <button type="button" onClick={demarrerCreation} disabled={creationEnCours}>
          Nouveau camion
        </button>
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
              {COLONNES_NUMERIQUES.map(({ champ, libelle }) => (
                <td key={champ}>
                  <input
                    aria-label={libelle}
                    type="number"
                    value={brouillon[champ]}
                    onChange={(e) =>
                      setBrouillon((b) => ({ ...b, [champ]: Number(e.target.value) }))
                    }
                  />
                </td>
              ))}
              <td>
                <select
                  aria-label="Statut"
                  value={brouillon.statut}
                  onChange={(e) =>
                    setBrouillon((b) => ({ ...b, statut: e.target.value as StatutCamion }))
                  }
                >
                  {Object.values(StatutCamion).map((valeur) => (
                    <option key={valeur} value={valeur}>
                      {LIBELLES_STATUT[valeur]}
                    </option>
                  ))}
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
            <tr key={ligne.id}>
              {ligne.getVisibleCells().map((cellule) => (
                <td key={cellule.id}>{flexRender(cellule.column.columnDef.cell, cellule.getContext())}</td>
              ))}
            </tr>
          ))}
          {camions.length === 0 && !creationEnCours && (
            <tr>
              <td colSpan={COLONNES_NUMERIQUES.length + 3}>Aucun camion pour l'instant.</td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
