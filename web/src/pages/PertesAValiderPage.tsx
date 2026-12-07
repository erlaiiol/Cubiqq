import { createColumnHelper, flexRender, getCoreRowModel, useReactTable } from "@tanstack/react-table";
import { useCallback, useEffect, useMemo, useState } from "react";
import { arretsApi } from "../api/arrets";
import { ApiError } from "../api/client";
import { declarationsPerteApi } from "../api/declarationsPerte";
import { lieuxApi } from "../api/lieux";
import { produitsApi } from "../api/produits";
import { tachesApi } from "../api/taches";
import { trajetsApi } from "../api/trajets";
import { StatutValidationTerrain, type DeclarationPerteLecture } from "../api/types";
import { libelleDeclarant, libelleTache, nomProduit, RESSOURCES_VIDES, type Ressources } from "./captureTerrain";

const colonnes = createColumnHelper<DeclarationPerteLecture>();

export function PertesAValiderPage() {
  const [declarations, setDeclarations] = useState<DeclarationPerteLecture[]>([]);
  const [ressources, setRessources] = useState<Ressources>(RESSOURCES_VIDES);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [actionEnCoursId, setActionEnCoursId] = useState<string | null>(null);

  const charger = useCallback(() => {
    setChargement(true);
    Promise.all([
      declarationsPerteApi.lister(StatutValidationTerrain.DECLAREE),
      tachesApi.lister(),
      trajetsApi.lister(),
      arretsApi.lister(),
      lieuxApi.lister(),
      produitsApi.lister(),
    ])
      .then(([declarationsChargees, taches, trajets, arrets, lieux, produits]) => {
        setDeclarations(declarationsChargees);
        setRessources({ taches, trajets, arrets, lieux, produits });
      })
      .catch((exc: unknown) =>
        setErreur(
          exc instanceof ApiError ? exc.message : "Impossible de charger les pertes à valider.",
        ),
      )
      .finally(() => setChargement(false));
  }, []);

  useEffect(() => charger(), [charger]);

  async function valider(declaration: DeclarationPerteLecture): Promise<void> {
    setActionEnCoursId(declaration.id);
    setMessage(null);
    setErreur(null);
    try {
      await declarationsPerteApi.valider(declaration.id);
      setDeclarations((precedentes) => precedentes.filter((d) => d.id !== declaration.id));
      setMessage("Déclaration validée : le stock a été décrémenté.");
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de validation.");
    } finally {
      setActionEnCoursId(null);
    }
  }

  async function rejeter(declaration: DeclarationPerteLecture): Promise<void> {
    const commentaire = window.prompt(
      "Commentaire de rejet (optionnel) :",
      "",
    );
    if (commentaire === null) return;
    setActionEnCoursId(declaration.id);
    setMessage(null);
    setErreur(null);
    try {
      await declarationsPerteApi.rejeter(declaration.id, commentaire || undefined);
      setDeclarations((precedentes) => precedentes.filter((d) => d.id !== declaration.id));
      setMessage("Déclaration rejetée.");
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de rejet.");
    } finally {
      setActionEnCoursId(null);
    }
  }

  const colonnesTable = useMemo(
    () => [
      colonnes.accessor("tache_id", {
        header: "Tâche",
        cell: (info) => libelleTache(info.getValue(), ressources),
      }),
      colonnes.accessor("lignes", {
        header: "Produits perdus",
        cell: (info) =>
          info
            .getValue()
            .map((ligne) => `${nomProduit(ligne.produit_id, ressources.produits)} ×${ligne.quantite_perdue}`)
            .join(", "),
      }),
      colonnes.accessor("declare_par_id", {
        header: "Déclaré par",
        cell: (info) => libelleDeclarant(info.getValue()),
      }),
      colonnes.accessor("declare_le", {
        header: "Déclaré le",
        cell: (info) => new Date(info.getValue()).toLocaleString("fr-FR"),
      }),
      colonnes.display({
        id: "actions",
        header: "Actions",
        cell: (info) => {
          const declaration = info.row.original;
          const enCours = actionEnCoursId === declaration.id;
          return (
            <>
              <button type="button" onClick={() => valider(declaration)} disabled={enCours}>
                Valider
              </button>
              <button type="button" onClick={() => rejeter(declaration)} disabled={enCours}>
                Rejeter
              </button>
            </>
          );
        },
      }),
    ],
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [ressources, actionEnCoursId],
  );

  const table = useReactTable({
    data: declarations,
    columns: colonnesTable,
    getCoreRowModel: getCoreRowModel(),
    getRowId: (declaration) => declaration.id,
  });

  if (chargement) return <p>Chargement des pertes à valider...</p>;

  return (
    <div className="page-pertes-a-valider">
      <div className="page-barre">
        <h2>Pertes à valider</h2>
      </div>
      {erreur && (
        <p role="alert" className="message-erreur">
          {erreur}
        </p>
      )}
      {message && <p>{message}</p>}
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
          {table.getRowModel().rows.map((ligne) => (
            <tr key={ligne.id}>
              {ligne.getVisibleCells().map((cellule) => (
                <td key={cellule.id}>{flexRender(cellule.column.columnDef.cell, cellule.getContext())}</td>
              ))}
            </tr>
          ))}
          {declarations.length === 0 && (
            <tr>
              <td colSpan={5}>Aucune perte à valider pour le moment.</td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
