import { createColumnHelper, flexRender, getCoreRowModel, useReactTable } from "@tanstack/react-table";
import { useCallback, useEffect, useMemo, useState } from "react";
import { ApiError } from "../api/client";
import { journeesApi } from "../api/journees";
import type { Journee, JourneeEcriture } from "../api/types";

function aujourdhui(): string {
  return new Date().toISOString().slice(0, 10);
}

const colonnes = createColumnHelper<Journee>();

export function JourneesPage() {
  const [journees, setJournees] = useState<Journee[]>([]);
  const [corbeille, setCorbeille] = useState(false);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState<string | null>(null);
  const [ligneEnEdition, setLigneEnEdition] = useState<string | null>(null);
  const [creationEnCours, setCreationEnCours] = useState(false);
  const [brouillon, setBrouillon] = useState<JourneeEcriture>({ date: aujourdhui() });

  const charger = useCallback((vueCorbeille: boolean) => {
    setChargement(true);
    journeesApi
      .lister(vueCorbeille)
      .then(setJournees)
      .catch((exc: unknown) =>
        setErreur(exc instanceof ApiError ? exc.message : "Impossible de charger les journées."),
      )
      .finally(() => setChargement(false));
  }, []);

  useEffect(() => charger(corbeille), [charger, corbeille]);

  function basculerCorbeille(): void {
    setLigneEnEdition(null);
    setCreationEnCours(false);
    setCorbeille((v) => !v);
  }

  function demarrerEdition(journee: Journee): void {
    setCreationEnCours(false);
    setLigneEnEdition(journee.id);
    setBrouillon(journee);
    setErreur(null);
  }

  function demarrerCreation(): void {
    setLigneEnEdition(null);
    setCreationEnCours(true);
    setBrouillon({ date: aujourdhui() });
    setErreur(null);
  }

  function annuler(): void {
    setLigneEnEdition(null);
    setCreationEnCours(false);
  }

  async function enregistrer(): Promise<void> {
    try {
      if (creationEnCours) {
        const cree = await journeesApi.creer(brouillon);
        setJournees((precedentes) => [...precedentes, cree].sort((a, b) => a.date.localeCompare(b.date)));
        setCreationEnCours(false);
      } else if (ligneEnEdition) {
        const modifiee = await journeesApi.modifier(ligneEnEdition, brouillon);
        setJournees((precedentes) => precedentes.map((j) => (j.id === modifiee.id ? modifiee : j)));
        setLigneEnEdition(null);
      }
      setErreur(null);
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur d'enregistrement.");
    }
  }

  async function mettreALaCorbeille(journee: Journee): Promise<void> {
    if (!window.confirm(`Mettre la journée du ${journee.date} à la corbeille ?`)) return;
    try {
      await journeesApi.mettreALaCorbeille(journee.id);
      setJournees((precedentes) => precedentes.filter((j) => j.id !== journee.id));
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de suppression.");
    }
  }

  async function restaurer(journee: Journee): Promise<void> {
    try {
      await journeesApi.restaurer(journee.id);
      setJournees((precedentes) => precedentes.filter((j) => j.id !== journee.id));
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de restauration.");
    }
  }

  const colonnesTable = useMemo(
    () => [
      colonnes.accessor("date", {
        header: "Date",
        cell: (info) => {
          const journee = info.row.original;
          if (journee.id === ligneEnEdition) {
            return (
              <input
                aria-label="Date"
                type="date"
                value={brouillon.date}
                onChange={(e) => setBrouillon({ date: e.target.value })}
              />
            );
          }
          return info.getValue();
        },
      }),
      colonnes.display({
        id: "actions",
        header: "Actions",
        cell: (info) => {
          const journee = info.row.original;
          if (journee.id === ligneEnEdition) {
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
              <button type="button" onClick={() => restaurer(journee)}>
                Restaurer
              </button>
            );
          }
          return (
            <>
              <button type="button" onClick={() => demarrerEdition(journee)}>
                Modifier
              </button>
              <button type="button" onClick={() => mettreALaCorbeille(journee)}>
                Supprimer
              </button>
            </>
          );
        },
      }),
    ],
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [ligneEnEdition, brouillon, corbeille],
  );

  const table = useReactTable({
    data: journees,
    columns: colonnesTable,
    getCoreRowModel: getCoreRowModel(),
    getRowId: (journee) => journee.id,
  });

  if (chargement) return <p>Chargement des journées...</p>;

  return (
    <div className="page-journees">
      <div className="page-barre">
        <h2>Journées</h2>
        <div>
          <button type="button" onClick={basculerCorbeille}>
            {corbeille ? "Voir les journées actives" : "Voir la corbeille"}
          </button>
          {!corbeille && (
            <button type="button" onClick={demarrerCreation} disabled={creationEnCours}>
              Nouvelle journée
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
                  aria-label="Date"
                  type="date"
                  value={brouillon.date}
                  onChange={(e) => setBrouillon({ date: e.target.value })}
                />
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
          {journees.length === 0 && !creationEnCours && (
            <tr>
              <td colSpan={2}>{corbeille ? "Corbeille vide." : "Aucune journée pour l'instant."}</td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
