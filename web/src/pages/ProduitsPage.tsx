import { createColumnHelper, flexRender, getCoreRowModel, useReactTable } from "@tanstack/react-table";
import { useCallback, useEffect, useMemo, useState } from "react";
import { produitsApi } from "../api/produits";
import { ApiError } from "../api/client";
import type { Produit, ProduitEcriture } from "../api/types";

const PRODUIT_VIDE: ProduitEcriture = {
  nom: "",
  poids_unitaire_kg: 0,
  longueur_cm: 0,
  largeur_cm: 0,
  hauteur_cm: 0,
  stock_total: 0,
  prix_achat_unitaire_eur: 0,
  prix_vente_unitaire_eur: 0,
};

type ChampNumerique =
  | "poids_unitaire_kg"
  | "longueur_cm"
  | "largeur_cm"
  | "hauteur_cm"
  | "stock_total"
  | "prix_achat_unitaire_eur"
  | "prix_vente_unitaire_eur";

const COLONNES_NUMERIQUES: { champ: ChampNumerique; libelle: string }[] = [
  { champ: "poids_unitaire_kg", libelle: "Poids unit. (kg)" },
  { champ: "longueur_cm", libelle: "Longueur (cm)" },
  { champ: "largeur_cm", libelle: "Largeur (cm)" },
  { champ: "hauteur_cm", libelle: "Hauteur (cm)" },
  { champ: "stock_total", libelle: "Stock total" },
  { champ: "prix_achat_unitaire_eur", libelle: "Prix achat (€)" },
  { champ: "prix_vente_unitaire_eur", libelle: "Prix vente (€)" },
];

const colonnes = createColumnHelper<Produit>();

export function ProduitsPage() {
  const [produits, setProduits] = useState<Produit[]>([]);
  const [corbeille, setCorbeille] = useState(false);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState<string | null>(null);
  const [ligneEnEdition, setLigneEnEdition] = useState<string | null>(null);
  const [creationEnCours, setCreationEnCours] = useState(false);
  const [brouillon, setBrouillon] = useState<ProduitEcriture>(PRODUIT_VIDE);

  const charger = useCallback((vueCorbeille: boolean) => {
    setChargement(true);
    produitsApi
      .lister(vueCorbeille)
      .then(setProduits)
      .catch((exc: unknown) =>
        setErreur(exc instanceof ApiError ? exc.message : "Impossible de charger les produits."),
      )
      .finally(() => setChargement(false));
  }, []);

  useEffect(() => charger(corbeille), [charger, corbeille]);

  function basculerCorbeille(): void {
    setLigneEnEdition(null);
    setCreationEnCours(false);
    setCorbeille((v) => !v);
  }

  function demarrerEdition(produit: Produit): void {
    setCreationEnCours(false);
    setLigneEnEdition(produit.id);
    setBrouillon(produit);
    setErreur(null);
  }

  function demarrerCreation(): void {
    setLigneEnEdition(null);
    setCreationEnCours(true);
    setBrouillon(PRODUIT_VIDE);
    setErreur(null);
  }

  function annuler(): void {
    setLigneEnEdition(null);
    setCreationEnCours(false);
  }

  async function enregistrer(): Promise<void> {
    try {
      if (creationEnCours) {
        const cree = await produitsApi.creer(brouillon);
        setProduits((precedents) => [...precedents, cree].sort((a, b) => a.nom.localeCompare(b.nom)));
        setCreationEnCours(false);
      } else if (ligneEnEdition) {
        const modifie = await produitsApi.modifier(ligneEnEdition, brouillon);
        setProduits((precedents) => precedents.map((p) => (p.id === modifie.id ? modifie : p)));
        setLigneEnEdition(null);
      }
      setErreur(null);
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur d'enregistrement.");
    }
  }

  async function mettreALaCorbeille(produit: Produit): Promise<void> {
    if (!window.confirm(`Mettre le produit "${produit.nom}" à la corbeille ?`)) return;
    try {
      await produitsApi.mettreALaCorbeille(produit.id);
      setProduits((precedents) => precedents.filter((p) => p.id !== produit.id));
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de suppression.");
    }
  }

  async function restaurer(produit: Produit): Promise<void> {
    try {
      await produitsApi.restaurer(produit.id);
      setProduits((precedents) => precedents.filter((p) => p.id !== produit.id));
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de restauration.");
    }
  }

  const colonnesTable = useMemo(
    () => [
      colonnes.accessor("nom", {
        header: "Nom",
        cell: (info) => {
          const produit = info.row.original;
          if (produit.id === ligneEnEdition) {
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
            const produit = info.row.original;
            if (produit.id === ligneEnEdition) {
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
      colonnes.display({
        id: "actions",
        header: "Actions",
        cell: (info) => {
          const produit = info.row.original;
          if (produit.id === ligneEnEdition) {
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
              <button type="button" onClick={() => restaurer(produit)}>
                Restaurer
              </button>
            );
          }
          return (
            <>
              <button type="button" onClick={() => demarrerEdition(produit)}>
                Modifier
              </button>
              <button type="button" onClick={() => mettreALaCorbeille(produit)}>
                Supprimer
              </button>
            </>
          );
        },
      }),
    ],
    // `brouillon`/`ligneEnEdition`/`corbeille` conditionnent le rendu de chaque cellule —
    // doivent redéclencher `useReactTable` pour rester synchronisés.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [ligneEnEdition, brouillon, corbeille],
  );

  const table = useReactTable({
    data: produits,
    columns: colonnesTable,
    getCoreRowModel: getCoreRowModel(),
    getRowId: (produit) => produit.id,
  });

  if (chargement) return <p>Chargement des produits...</p>;

  return (
    <div className="page-produits">
      <div className="page-barre">
        <h2>Produits</h2>
        <div>
          <button type="button" onClick={basculerCorbeille}>
            {corbeille ? "Voir les produits actifs" : "Voir la corbeille"}
          </button>
          {!corbeille && (
            <button type="button" onClick={demarrerCreation} disabled={creationEnCours}>
              Nouveau produit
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
          {produits.length === 0 && !creationEnCours && (
            <tr>
              <td colSpan={COLONNES_NUMERIQUES.length + 2}>
                {corbeille ? "Corbeille vide." : "Aucun produit pour l'instant."}
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
