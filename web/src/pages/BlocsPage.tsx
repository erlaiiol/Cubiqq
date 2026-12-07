import { createColumnHelper, flexRender, getCoreRowModel, useReactTable } from "@tanstack/react-table";
import { useCallback, useEffect, useMemo, useState } from "react";
import { blocsApi } from "../api/blocs";
import { camionsApi } from "../api/camions";
import { ApiError } from "../api/client";
import { produitsApi } from "../api/produits";
import {
  FixationContenu,
  TypeMobilite,
  type Bloc,
  type BlocEcriture,
  type Camion,
  type LigneCompositionBloc,
  type Produit,
} from "../api/types";

const BLOC_VIDE: BlocEcriture = {
  identifiant: "",
  type_mobilite: TypeMobilite.CHARIOT_4_ROUES,
  longueur_cm: 0,
  largeur_cm: 0,
  hauteur_cm: 0,
  poids_kg: 0,
  destination: "",
  orientation_autorisee: true,
  empilable: false,
  charge_max_supportee_kg: null,
  fixation_contenu: FixationContenu.STABLE_SANS_FIXATION,
  // Listes/objets imbriqués non exposés dans la grille (même précédent que
  // `essieux`/`contraintes` de CamionsPage, voir phase 35) : préservés tels quels en édition,
  // vides à la création.
  contraintes: [],
  volume_m3: null,
  composition: [],
  camion_id: null,
  // Aucun onglet Lieux à ce stade de la phase 36 — préservé tel quel en édition, `null` à la
  // création, comme `contraintes` ci-dessus.
  lieu_id: null,
};

const LIBELLES_TYPE_MOBILITE: Record<TypeMobilite, string> = {
  [TypeMobilite.CHARIOT_4_ROUES]: "Chariot 4 roues",
  [TypeMobilite.CHARIOT_2_ROUES]: "Chariot 2 roues",
  [TypeMobilite.PALETTE]: "Palette",
  [TypeMobilite.PORTE_MANUELLEMENT]: "Porté manuellement",
};

const LIBELLES_FIXATION: Record<FixationContenu, string> = {
  [FixationContenu.FILME]: "Filmé",
  [FixationContenu.SANGLE]: "Sanglé",
  [FixationContenu.STABLE_SANS_FIXATION]: "Stable sans fixation",
};

type ChampNumerique = "longueur_cm" | "largeur_cm" | "hauteur_cm" | "poids_kg";

const COLONNES_NUMERIQUES: { champ: ChampNumerique; libelle: string }[] = [
  { champ: "longueur_cm", libelle: "Longueur (cm)" },
  { champ: "largeur_cm", libelle: "Largeur (cm)" },
  { champ: "hauteur_cm", libelle: "Hauteur (cm)" },
  { champ: "poids_kg", libelle: "Poids (kg)" },
];

function EditeurComposition({
  composition,
  produits,
  onChange,
  onEstimer,
  estimationEnCours,
}: {
  composition: LigneCompositionBloc[];
  produits: Produit[];
  onChange: (composition: LigneCompositionBloc[]) => void;
  onEstimer: () => void;
  estimationEnCours: boolean;
}) {
  function ajouterLigne(): void {
    if (produits.length === 0) return;
    onChange([...composition, { produit_id: produits[0].id, quantite: 1 }]);
  }

  function modifierLigne(index: number, champ: "produit_id" | "quantite", valeur: string): void {
    onChange(
      composition.map((l, i) =>
        i === index ? { ...l, [champ]: champ === "quantite" ? Number(valeur) : valeur } : l,
      ),
    );
  }

  function retirerLigne(index: number): void {
    onChange(composition.filter((_, i) => i !== index));
  }

  return (
    <div className="editeur-capacites">
      {composition.map((ligne, index) => (
        <div key={index} className="editeur-capacites__ligne">
          <select
            aria-label="Produit"
            value={ligne.produit_id}
            onChange={(e) => modifierLigne(index, "produit_id", e.target.value)}
          >
            {produits.map((produit) => (
              <option key={produit.id} value={produit.id}>
                {produit.nom}
              </option>
            ))}
          </select>
          <input
            aria-label="Quantité"
            type="number"
            value={ligne.quantite}
            onChange={(e) => modifierLigne(index, "quantite", e.target.value)}
          />
          <button type="button" onClick={() => retirerLigne(index)} aria-label="Retirer cette ligne">
            ×
          </button>
        </div>
      ))}
      <div className="editeur-capacites__ligne">
        <button type="button" onClick={ajouterLigne} disabled={produits.length === 0}>
          + Ligne
        </button>
        <button
          type="button"
          onClick={onEstimer}
          disabled={composition.length === 0 || estimationEnCours}
        >
          Estimer
        </button>
      </div>
    </div>
  );
}

const colonnes = createColumnHelper<Bloc>();

export function BlocsPage() {
  const [blocs, setBlocs] = useState<Bloc[]>([]);
  const [produits, setProduits] = useState<Produit[]>([]);
  const [camions, setCamions] = useState<Camion[]>([]);
  const [corbeille, setCorbeille] = useState(false);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState<string | null>(null);
  const [avertissements, setAvertissements] = useState<string[]>([]);
  const [estimationEnCours, setEstimationEnCours] = useState(false);
  const [ligneEnEdition, setLigneEnEdition] = useState<string | null>(null);
  const [creationEnCours, setCreationEnCours] = useState(false);
  const [brouillon, setBrouillon] = useState<BlocEcriture>(BLOC_VIDE);

  const charger = useCallback((vueCorbeille: boolean) => {
    setChargement(true);
    Promise.all([blocsApi.lister(vueCorbeille), produitsApi.lister(), camionsApi.lister()])
      .then(([blocsCharges, produitsCharges, camionsCharges]) => {
        setBlocs(blocsCharges);
        setProduits(produitsCharges);
        setCamions(camionsCharges);
      })
      .catch((exc: unknown) =>
        setErreur(exc instanceof ApiError ? exc.message : "Impossible de charger les blocs."),
      )
      .finally(() => setChargement(false));
  }, []);

  useEffect(() => charger(corbeille), [charger, corbeille]);

  function nomCamion(id: string | null): string {
    if (!id) return "—";
    return camions.find((c) => c.id === id)?.nom ?? "(camion inconnu)";
  }

  function basculerCorbeille(): void {
    setLigneEnEdition(null);
    setCreationEnCours(false);
    setCorbeille((v) => !v);
  }

  function demarrerEdition(bloc: Bloc): void {
    setCreationEnCours(false);
    setLigneEnEdition(bloc.id);
    setBrouillon(bloc);
    setAvertissements([]);
    setErreur(null);
  }

  function demarrerCreation(): void {
    setLigneEnEdition(null);
    setCreationEnCours(true);
    setBrouillon(BLOC_VIDE);
    setAvertissements([]);
    setErreur(null);
  }

  function annuler(): void {
    setLigneEnEdition(null);
    setCreationEnCours(false);
    setAvertissements([]);
  }

  async function estimer(): Promise<void> {
    setEstimationEnCours(true);
    try {
      const resultat = await blocsApi.estimerComposition(
        brouillon.composition,
        ligneEnEdition ?? undefined,
      );
      setBrouillon((b) => ({
        ...b,
        longueur_cm: resultat.longueur_cm,
        largeur_cm: resultat.largeur_cm,
        hauteur_cm: resultat.hauteur_cm,
        poids_kg: resultat.poids_kg,
      }));
      setAvertissements(resultat.avertissements);
      setErreur(null);
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur d'estimation.");
    } finally {
      setEstimationEnCours(false);
    }
  }

  async function enregistrer(): Promise<void> {
    try {
      if (creationEnCours) {
        const cree = await blocsApi.creer(brouillon);
        setBlocs((precedents) => [...precedents, cree].sort((a, b) => a.identifiant.localeCompare(b.identifiant)));
        setCreationEnCours(false);
      } else if (ligneEnEdition) {
        const modifie = await blocsApi.modifier(ligneEnEdition, brouillon);
        setBlocs((precedents) => precedents.map((bl) => (bl.id === modifie.id ? modifie : bl)));
        setLigneEnEdition(null);
      }
      setAvertissements([]);
      setErreur(null);
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur d'enregistrement.");
    }
  }

  async function mettreALaCorbeille(bloc: Bloc): Promise<void> {
    if (!window.confirm(`Mettre le bloc "${bloc.identifiant}" à la corbeille ?`)) return;
    try {
      await blocsApi.mettreALaCorbeille(bloc.id);
      setBlocs((precedents) => precedents.filter((bl) => bl.id !== bloc.id));
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de suppression.");
    }
  }

  async function restaurer(bloc: Bloc): Promise<void> {
    try {
      await blocsApi.restaurer(bloc.id);
      setBlocs((precedents) => precedents.filter((bl) => bl.id !== bloc.id));
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de restauration.");
    }
  }

  const colonnesTable = useMemo(
    () => [
      colonnes.accessor("identifiant", {
        header: "Identifiant",
        cell: (info) => {
          const bloc = info.row.original;
          if (bloc.id === ligneEnEdition) {
            return (
              <input
                aria-label="Identifiant"
                value={brouillon.identifiant}
                onChange={(e) => setBrouillon((b) => ({ ...b, identifiant: e.target.value }))}
              />
            );
          }
          return info.getValue();
        },
      }),
      colonnes.accessor("type_mobilite", {
        header: "Type",
        cell: (info) => {
          const bloc = info.row.original;
          if (bloc.id === ligneEnEdition) {
            return (
              <select
                aria-label="Type"
                value={brouillon.type_mobilite}
                onChange={(e) =>
                  setBrouillon((b) => ({ ...b, type_mobilite: e.target.value as TypeMobilite }))
                }
              >
                {Object.values(TypeMobilite).map((valeur) => (
                  <option key={valeur} value={valeur}>
                    {LIBELLES_TYPE_MOBILITE[valeur]}
                  </option>
                ))}
              </select>
            );
          }
          return LIBELLES_TYPE_MOBILITE[info.getValue()];
        },
      }),
      colonnes.accessor("destination", {
        header: "Destination",
        cell: (info) => {
          const bloc = info.row.original;
          if (bloc.id === ligneEnEdition) {
            return (
              <input
                aria-label="Destination"
                value={brouillon.destination}
                onChange={(e) => setBrouillon((b) => ({ ...b, destination: e.target.value }))}
              />
            );
          }
          return info.getValue();
        },
      }),
      colonnes.accessor("composition", {
        header: "Composition",
        cell: (info) => {
          const bloc = info.row.original;
          if (bloc.id === ligneEnEdition) {
            return (
              <EditeurComposition
                composition={brouillon.composition}
                produits={produits}
                onChange={(composition) => setBrouillon((b) => ({ ...b, composition }))}
                onEstimer={estimer}
                estimationEnCours={estimationEnCours}
              />
            );
          }
          const composition = info.getValue();
          if (composition.length === 0) return "—";
          return composition
            .map((l) => `${produits.find((p) => p.id === l.produit_id)?.nom ?? "?"} ×${l.quantite}`)
            .join(", ");
        },
      }),
      ...COLONNES_NUMERIQUES.map(({ champ, libelle }) =>
        colonnes.accessor(champ, {
          header: libelle,
          cell: (info) => {
            const bloc = info.row.original;
            if (bloc.id === ligneEnEdition) {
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
      colonnes.accessor("fixation_contenu", {
        header: "Fixation",
        cell: (info) => {
          const bloc = info.row.original;
          if (bloc.id === ligneEnEdition) {
            return (
              <select
                aria-label="Fixation"
                value={brouillon.fixation_contenu}
                onChange={(e) =>
                  setBrouillon((b) => ({ ...b, fixation_contenu: e.target.value as FixationContenu }))
                }
              >
                {Object.values(FixationContenu).map((valeur) => (
                  <option key={valeur} value={valeur}>
                    {LIBELLES_FIXATION[valeur]}
                  </option>
                ))}
              </select>
            );
          }
          return LIBELLES_FIXATION[info.getValue()];
        },
      }),
      colonnes.accessor("orientation_autorisee", {
        header: "Rotation autorisée",
        cell: (info) => {
          const bloc = info.row.original;
          if (bloc.id === ligneEnEdition) {
            return (
              <input
                aria-label="Rotation autorisée"
                type="checkbox"
                checked={brouillon.orientation_autorisee}
                onChange={(e) =>
                  setBrouillon((b) => ({ ...b, orientation_autorisee: e.target.checked }))
                }
              />
            );
          }
          return info.getValue() ? "Oui" : "Non";
        },
      }),
      colonnes.accessor("empilable", {
        header: "Empilable",
        cell: (info) => {
          const bloc = info.row.original;
          if (bloc.id === ligneEnEdition) {
            return (
              <input
                aria-label="Empilable"
                type="checkbox"
                checked={brouillon.empilable}
                onChange={(e) => setBrouillon((b) => ({ ...b, empilable: e.target.checked }))}
              />
            );
          }
          return info.getValue() ? "Oui" : "Non";
        },
      }),
      colonnes.accessor("camion_id", {
        header: "Camion",
        cell: (info) => {
          const bloc = info.row.original;
          if (bloc.id === ligneEnEdition) {
            return (
              <select
                aria-label="Camion"
                value={brouillon.camion_id ?? ""}
                onChange={(e) =>
                  setBrouillon((b) => ({ ...b, camion_id: e.target.value || null }))
                }
              >
                <option value="">— aucun —</option>
                {camions.map((camion) => (
                  <option key={camion.id} value={camion.id}>
                    {camion.nom}
                  </option>
                ))}
              </select>
            );
          }
          return nomCamion(info.getValue());
        },
      }),
      colonnes.accessor("statut", {
        header: "Statut",
        cell: (info) => info.getValue(),
      }),
      colonnes.accessor("valeur_totale_eur", {
        header: "Valeur (€)",
        cell: (info) => info.getValue().toFixed(2),
      }),
      colonnes.display({
        id: "actions",
        header: "Actions",
        cell: (info) => {
          const bloc = info.row.original;
          if (bloc.id === ligneEnEdition) {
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
              <button type="button" onClick={() => restaurer(bloc)}>
                Restaurer
              </button>
            );
          }
          return (
            <>
              <button type="button" onClick={() => demarrerEdition(bloc)}>
                Modifier
              </button>
              <button type="button" onClick={() => mettreALaCorbeille(bloc)}>
                Supprimer
              </button>
            </>
          );
        },
      }),
    ],
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [ligneEnEdition, brouillon, corbeille, produits, camions, estimationEnCours],
  );

  const table = useReactTable({
    data: blocs,
    columns: colonnesTable,
    getCoreRowModel: getCoreRowModel(),
    getRowId: (bloc) => bloc.id,
  });

  if (chargement) return <p>Chargement des blocs...</p>;

  return (
    <div className="page-blocs">
      <div className="page-barre">
        <h2>Blocs</h2>
        <div>
          <button type="button" onClick={basculerCorbeille}>
            {corbeille ? "Voir les blocs actifs" : "Voir la corbeille"}
          </button>
          {!corbeille && (
            <button type="button" onClick={demarrerCreation} disabled={creationEnCours}>
              Nouveau bloc
            </button>
          )}
        </div>
      </div>
      {erreur && (
        <p role="alert" className="message-erreur">
          {erreur}
        </p>
      )}
      {avertissements.length > 0 && (
        <ul className="liste-avertissements">
          {avertissements.map((a) => (
            <li key={a}>{a}</li>
          ))}
        </ul>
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
                  aria-label="Identifiant"
                  value={brouillon.identifiant}
                  onChange={(e) => setBrouillon((b) => ({ ...b, identifiant: e.target.value }))}
                />
              </td>
              <td>
                <select
                  aria-label="Type"
                  value={brouillon.type_mobilite}
                  onChange={(e) =>
                    setBrouillon((b) => ({ ...b, type_mobilite: e.target.value as TypeMobilite }))
                  }
                >
                  {Object.values(TypeMobilite).map((valeur) => (
                    <option key={valeur} value={valeur}>
                      {LIBELLES_TYPE_MOBILITE[valeur]}
                    </option>
                  ))}
                </select>
              </td>
              <td>
                <input
                  aria-label="Destination"
                  value={brouillon.destination}
                  onChange={(e) => setBrouillon((b) => ({ ...b, destination: e.target.value }))}
                />
              </td>
              <td>
                <EditeurComposition
                  composition={brouillon.composition}
                  produits={produits}
                  onChange={(composition) => setBrouillon((b) => ({ ...b, composition }))}
                  onEstimer={estimer}
                  estimationEnCours={estimationEnCours}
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
                  aria-label="Fixation"
                  value={brouillon.fixation_contenu}
                  onChange={(e) =>
                    setBrouillon((b) => ({ ...b, fixation_contenu: e.target.value as FixationContenu }))
                  }
                >
                  {Object.values(FixationContenu).map((valeur) => (
                    <option key={valeur} value={valeur}>
                      {LIBELLES_FIXATION[valeur]}
                    </option>
                  ))}
                </select>
              </td>
              <td>
                <input
                  aria-label="Rotation autorisée"
                  type="checkbox"
                  checked={brouillon.orientation_autorisee}
                  onChange={(e) =>
                    setBrouillon((b) => ({ ...b, orientation_autorisee: e.target.checked }))
                  }
                />
              </td>
              <td>
                <input
                  aria-label="Empilable"
                  type="checkbox"
                  checked={brouillon.empilable}
                  onChange={(e) => setBrouillon((b) => ({ ...b, empilable: e.target.checked }))}
                />
              </td>
              <td>
                <select
                  aria-label="Camion"
                  value={brouillon.camion_id ?? ""}
                  onChange={(e) => setBrouillon((b) => ({ ...b, camion_id: e.target.value || null }))}
                >
                  <option value="">— aucun —</option>
                  {camions.map((camion) => (
                    <option key={camion.id} value={camion.id}>
                      {camion.nom}
                    </option>
                  ))}
                </select>
              </td>
              <td>—</td>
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
            <tr key={ligne.id}>
              {ligne.getVisibleCells().map((cellule) => (
                <td key={cellule.id}>{flexRender(cellule.column.columnDef.cell, cellule.getContext())}</td>
              ))}
            </tr>
          ))}
          {blocs.length === 0 && !creationEnCours && (
            <tr>
              <td colSpan={COLONNES_NUMERIQUES.length + 9}>
                {corbeille ? "Corbeille vide." : "Aucun bloc pour l'instant."}
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
