import { createColumnHelper, flexRender, getCoreRowModel, useReactTable } from "@tanstack/react-table";
import { useCallback, useEffect, useMemo, useState } from "react";
import { boitesApi } from "../api/boites";
import { ApiError } from "../api/client";
import { produitsApi } from "../api/produits";
import type { Boite, BoiteEcriture, Produit } from "../api/types";

const BOITE_VIDE: BoiteEcriture = {
  nom: "",
  longueur_cm: 0,
  largeur_cm: 0,
  hauteur_cm: 0,
  poids_kg: 0,
  stock_total: 0,
  capacites: [],
  prix_unitaire_eur: 0,
};

type ChampNumerique = "longueur_cm" | "largeur_cm" | "hauteur_cm" | "poids_kg" | "stock_total" | "prix_unitaire_eur";

const COLONNES_NUMERIQUES: { champ: ChampNumerique; libelle: string }[] = [
  { champ: "longueur_cm", libelle: "Longueur (cm)" },
  { champ: "largeur_cm", libelle: "Largeur (cm)" },
  { champ: "hauteur_cm", libelle: "Hauteur (cm)" },
  { champ: "poids_kg", libelle: "Poids (kg)" },
  { champ: "stock_total", libelle: "Stock total" },
  { champ: "prix_unitaire_eur", libelle: "Prix unit. (€)" },
];

function EditeurCapacites({
  capacites,
  produits,
  onChange,
}: {
  capacites: BoiteEcriture["capacites"];
  produits: Produit[];
  onChange: (capacites: BoiteEcriture["capacites"]) => void;
}) {
  function ajouterLigne(): void {
    const premierProduit = produits.find((p) => !capacites.some((c) => c.produit_id === p.id));
    if (!premierProduit) return;
    onChange([...capacites, { produit_id: premierProduit.id, quantite_max: 1 }]);
  }

  function modifierLigne(index: number, champ: "produit_id" | "quantite_max", valeur: string): void {
    onChange(
      capacites.map((c, i) =>
        i === index ? { ...c, [champ]: champ === "quantite_max" ? Number(valeur) : valeur } : c,
      ),
    );
  }

  function retirerLigne(index: number): void {
    onChange(capacites.filter((_, i) => i !== index));
  }

  return (
    <div className="editeur-capacites">
      {capacites.map((capacite, index) => (
        <div key={index} className="editeur-capacites__ligne">
          <select
            aria-label="Produit"
            value={capacite.produit_id}
            onChange={(e) => modifierLigne(index, "produit_id", e.target.value)}
          >
            {produits.map((produit) => (
              <option key={produit.id} value={produit.id}>
                {produit.nom}
              </option>
            ))}
          </select>
          <input
            aria-label="Quantité max"
            type="number"
            value={capacite.quantite_max}
            onChange={(e) => modifierLigne(index, "quantite_max", e.target.value)}
          />
          <button type="button" onClick={() => retirerLigne(index)} aria-label="Retirer cette capacité">
            ×
          </button>
        </div>
      ))}
      <button type="button" onClick={ajouterLigne} disabled={capacites.length >= produits.length}>
        + Capacité
      </button>
    </div>
  );
}

const colonnes = createColumnHelper<Boite>();

export function BoitesPage() {
  const [boites, setBoites] = useState<Boite[]>([]);
  const [produits, setProduits] = useState<Produit[]>([]);
  const [corbeille, setCorbeille] = useState(false);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState<string | null>(null);
  const [ligneEnEdition, setLigneEnEdition] = useState<string | null>(null);
  const [creationEnCours, setCreationEnCours] = useState(false);
  const [brouillon, setBrouillon] = useState<BoiteEcriture>(BOITE_VIDE);

  const charger = useCallback((vueCorbeille: boolean) => {
    setChargement(true);
    Promise.all([boitesApi.lister(vueCorbeille), produitsApi.lister()])
      .then(([boitesChargees, produitsCharges]) => {
        setBoites(boitesChargees);
        setProduits(produitsCharges);
      })
      .catch((exc: unknown) =>
        setErreur(exc instanceof ApiError ? exc.message : "Impossible de charger les boîtes."),
      )
      .finally(() => setChargement(false));
  }, []);

  useEffect(() => charger(corbeille), [charger, corbeille]);

  function nomProduit(id: string): string {
    return produits.find((p) => p.id === id)?.nom ?? "(produit inconnu)";
  }

  function basculerCorbeille(): void {
    setLigneEnEdition(null);
    setCreationEnCours(false);
    setCorbeille((v) => !v);
  }

  function demarrerEdition(boite: Boite): void {
    setCreationEnCours(false);
    setLigneEnEdition(boite.id);
    setBrouillon(boite);
    setErreur(null);
  }

  function demarrerCreation(): void {
    setLigneEnEdition(null);
    setCreationEnCours(true);
    setBrouillon(BOITE_VIDE);
    setErreur(null);
  }

  function annuler(): void {
    setLigneEnEdition(null);
    setCreationEnCours(false);
  }

  async function enregistrer(): Promise<void> {
    try {
      if (creationEnCours) {
        const cree = await boitesApi.creer(brouillon);
        setBoites((precedents) => [...precedents, cree].sort((a, b) => a.nom.localeCompare(b.nom)));
        setCreationEnCours(false);
      } else if (ligneEnEdition) {
        const modifie = await boitesApi.modifier(ligneEnEdition, brouillon);
        setBoites((precedents) => precedents.map((b) => (b.id === modifie.id ? modifie : b)));
        setLigneEnEdition(null);
      }
      setErreur(null);
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur d'enregistrement.");
    }
  }

  async function mettreALaCorbeille(boite: Boite): Promise<void> {
    if (!window.confirm(`Mettre la boîte "${boite.nom}" à la corbeille ?`)) return;
    try {
      await boitesApi.mettreALaCorbeille(boite.id);
      setBoites((precedents) => precedents.filter((b) => b.id !== boite.id));
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de suppression.");
    }
  }

  async function restaurer(boite: Boite): Promise<void> {
    try {
      await boitesApi.restaurer(boite.id);
      setBoites((precedents) => precedents.filter((b) => b.id !== boite.id));
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de restauration.");
    }
  }

  const colonnesTable = useMemo(
    () => [
      colonnes.accessor("nom", {
        header: "Nom",
        cell: (info) => {
          const boite = info.row.original;
          if (boite.id === ligneEnEdition) {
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
            const boite = info.row.original;
            if (boite.id === ligneEnEdition) {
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
      colonnes.accessor("capacites", {
        header: "Capacités",
        cell: (info) => {
          const boite = info.row.original;
          if (boite.id === ligneEnEdition) {
            return (
              <EditeurCapacites
                capacites={brouillon.capacites}
                produits={produits}
                onChange={(capacites) => setBrouillon((b) => ({ ...b, capacites }))}
              />
            );
          }
          const capacites = info.getValue();
          if (capacites.length === 0) return "—";
          return capacites.map((c) => `${nomProduit(c.produit_id)} ×${c.quantite_max}`).join(", ");
        },
      }),
      colonnes.display({
        id: "actions",
        header: "Actions",
        cell: (info) => {
          const boite = info.row.original;
          if (boite.id === ligneEnEdition) {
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
              <button type="button" onClick={() => restaurer(boite)}>
                Restaurer
              </button>
            );
          }
          return (
            <>
              <button type="button" onClick={() => demarrerEdition(boite)}>
                Modifier
              </button>
              <button type="button" onClick={() => mettreALaCorbeille(boite)}>
                Supprimer
              </button>
            </>
          );
        },
      }),
    ],
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [ligneEnEdition, brouillon, corbeille, produits],
  );

  const table = useReactTable({
    data: boites,
    columns: colonnesTable,
    getCoreRowModel: getCoreRowModel(),
    getRowId: (boite) => boite.id,
  });

  if (chargement) return <p>Chargement des boîtes...</p>;

  return (
    <div className="page-boites">
      <div className="page-barre">
        <h2>Boîtes</h2>
        <div>
          <button type="button" onClick={basculerCorbeille}>
            {corbeille ? "Voir les boîtes actives" : "Voir la corbeille"}
          </button>
          {!corbeille && (
            <button type="button" onClick={demarrerCreation} disabled={creationEnCours || produits.length === 0}>
              Nouvelle boîte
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
                <EditeurCapacites
                  capacites={brouillon.capacites}
                  produits={produits}
                  onChange={(capacites) => setBrouillon((b) => ({ ...b, capacites }))}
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
          {boites.length === 0 && !creationEnCours && (
            <tr>
              <td colSpan={COLONNES_NUMERIQUES.length + 3}>
                {corbeille ? "Corbeille vide." : "Aucune boîte pour l'instant."}
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
