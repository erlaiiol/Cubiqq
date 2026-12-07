import { createColumnHelper, flexRender, getCoreRowModel, useReactTable } from "@tanstack/react-table";
import { Fragment, useCallback, useEffect, useMemo, useState } from "react";
import { ApiError } from "../api/client";
import { employesApi } from "../api/employes";
import type {
  Employe,
  EmployeEcriture,
  HabiliteEmploye,
  HabiliteEmployeEcriture,
  IndisponibiliteEmploye,
  IndisponibiliteEmployeEcriture,
} from "../api/types";

const EMPLOYE_VIDE: EmployeEcriture = {
  nom: "",
  telephone: null,
  taux_horaire_eur: null,
};

const HABILITATION_VIDE: HabiliteEmployeEcriture = { libelle: "", expire_le: null };

function aujourdhui(): string {
  return new Date().toISOString().slice(0, 10);
}

const INDISPONIBILITE_VIDE: IndisponibiliteEmployeEcriture = {
  debut_le: aujourdhui(),
  fin_le: aujourdhui(),
  motif: null,
};

function PanneauRessourcesEmploye({ employe }: { employe: Employe }) {
  const [habilitations, setHabilitations] = useState<HabiliteEmploye[]>([]);
  const [indisponibilites, setIndisponibilites] = useState<IndisponibiliteEmploye[]>([]);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState<string | null>(null);
  const [nouvelleHabilitation, setNouvelleHabilitation] = useState(HABILITATION_VIDE);
  const [nouvelleIndisponibilite, setNouvelleIndisponibilite] = useState(INDISPONIBILITE_VIDE);

  const charger = useCallback(() => {
    setChargement(true);
    Promise.all([employesApi.listerHabilitations(employe.id), employesApi.listerIndisponibilites(employe.id)])
      .then(([h, i]) => {
        setHabilitations(h);
        setIndisponibilites(i);
      })
      .catch((exc: unknown) =>
        setErreur(exc instanceof ApiError ? exc.message : "Impossible de charger les ressources."),
      )
      .finally(() => setChargement(false));
  }, [employe.id]);

  useEffect(() => charger(), [charger]);

  async function ajouterHabilitation(): Promise<void> {
    try {
      const creee = await employesApi.creerHabilitation(employe.id, nouvelleHabilitation);
      setHabilitations((precedentes) => [...precedentes, creee]);
      setNouvelleHabilitation(HABILITATION_VIDE);
      setErreur(null);
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur d'ajout de l'habilitation.");
    }
  }

  async function retirerHabilitation(habilitation: HabiliteEmploye): Promise<void> {
    try {
      await employesApi.supprimerHabilitation(employe.id, habilitation.id);
      setHabilitations((precedentes) => precedentes.filter((h) => h.id !== habilitation.id));
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de suppression de l'habilitation.");
    }
  }

  async function ajouterIndisponibilite(): Promise<void> {
    try {
      const creee = await employesApi.creerIndisponibilite(employe.id, nouvelleIndisponibilite);
      setIndisponibilites((precedentes) => [...precedentes, creee]);
      setNouvelleIndisponibilite(INDISPONIBILITE_VIDE);
      setErreur(null);
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur d'ajout de l'indisponibilité.");
    }
  }

  async function retirerIndisponibilite(indisponibilite: IndisponibiliteEmploye): Promise<void> {
    try {
      await employesApi.supprimerIndisponibilite(employe.id, indisponibilite.id);
      setIndisponibilites((precedentes) => precedentes.filter((i) => i.id !== indisponibilite.id));
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de suppression de l'indisponibilité.");
    }
  }

  if (chargement) return <p>Chargement des ressources...</p>;

  return (
    <div className="panneau-details">
      {erreur && (
        <p role="alert" className="message-erreur">
          {erreur}
        </p>
      )}
      <div className="panneau-details__section">
        <h4>Habilitations</h4>
        <div className="editeur-capacites__ligne">
          <input
            aria-label="Libellé de l'habilitation"
            value={nouvelleHabilitation.libelle}
            onChange={(e) => setNouvelleHabilitation((h) => ({ ...h, libelle: e.target.value }))}
          />
          <input
            aria-label="Expiration de l'habilitation"
            type="date"
            value={nouvelleHabilitation.expire_le ?? ""}
            onChange={(e) =>
              setNouvelleHabilitation((h) => ({ ...h, expire_le: e.target.value || null }))
            }
          />
          <button
            type="button"
            onClick={ajouterHabilitation}
            disabled={nouvelleHabilitation.libelle.length === 0}
          >
            Ajouter
          </button>
        </div>
        <ul>
          {habilitations.map((h) => (
            <li key={h.id}>
              {h.libelle}
              {h.expire_le ? ` (expire le ${h.expire_le})` : ""}{" "}
              <button type="button" onClick={() => retirerHabilitation(h)} aria-label={`Retirer ${h.libelle}`}>
                ×
              </button>
            </li>
          ))}
          {habilitations.length === 0 && <li>Aucune habilitation pour l'instant.</li>}
        </ul>
      </div>
      <div className="panneau-details__section">
        <h4>Indisponibilités</h4>
        <div className="editeur-capacites__ligne">
          <input
            aria-label="Début de l'indisponibilité"
            type="date"
            value={nouvelleIndisponibilite.debut_le}
            onChange={(e) => setNouvelleIndisponibilite((i) => ({ ...i, debut_le: e.target.value }))}
          />
          <input
            aria-label="Fin de l'indisponibilité"
            type="date"
            value={nouvelleIndisponibilite.fin_le}
            onChange={(e) => setNouvelleIndisponibilite((i) => ({ ...i, fin_le: e.target.value }))}
          />
          <input
            aria-label="Motif de l'indisponibilité"
            value={nouvelleIndisponibilite.motif ?? ""}
            onChange={(e) =>
              setNouvelleIndisponibilite((i) => ({ ...i, motif: e.target.value || null }))
            }
          />
          <button type="button" onClick={ajouterIndisponibilite}>
            Ajouter
          </button>
        </div>
        <ul>
          {indisponibilites.map((i) => (
            <li key={i.id}>
              Du {i.debut_le} au {i.fin_le}
              {i.motif ? ` — ${i.motif}` : ""}{" "}
              <button type="button" onClick={() => retirerIndisponibilite(i)} aria-label="Retirer cette indisponibilité">
                ×
              </button>
            </li>
          ))}
          {indisponibilites.length === 0 && <li>Aucune indisponibilité pour l'instant.</li>}
        </ul>
      </div>
    </div>
  );
}

const colonnes = createColumnHelper<Employe>();

export function EmployesPage() {
  const [employes, setEmployes] = useState<Employe[]>([]);
  const [corbeille, setCorbeille] = useState(false);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState<string | null>(null);
  const [ligneEnEdition, setLigneEnEdition] = useState<string | null>(null);
  const [creationEnCours, setCreationEnCours] = useState(false);
  const [brouillon, setBrouillon] = useState<EmployeEcriture>(EMPLOYE_VIDE);
  const [ligneDetailOuverte, setLigneDetailOuverte] = useState<string | null>(null);

  const charger = useCallback((vueCorbeille: boolean) => {
    setChargement(true);
    employesApi
      .lister(vueCorbeille)
      .then(setEmployes)
      .catch((exc: unknown) =>
        setErreur(exc instanceof ApiError ? exc.message : "Impossible de charger les employés."),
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

  function demarrerEdition(employe: Employe): void {
    setCreationEnCours(false);
    setLigneEnEdition(employe.id);
    setBrouillon(employe);
    setErreur(null);
  }

  function demarrerCreation(): void {
    setLigneEnEdition(null);
    setCreationEnCours(true);
    setBrouillon(EMPLOYE_VIDE);
    setErreur(null);
  }

  function annuler(): void {
    setLigneEnEdition(null);
    setCreationEnCours(false);
  }

  function basculerDetails(employe: Employe): void {
    setLigneDetailOuverte((precedent) => (precedent === employe.id ? null : employe.id));
  }

  async function enregistrer(): Promise<void> {
    try {
      if (creationEnCours) {
        const cree = await employesApi.creer(brouillon);
        setEmployes((precedents) => [...precedents, cree].sort((a, b) => a.nom.localeCompare(b.nom)));
        setCreationEnCours(false);
      } else if (ligneEnEdition) {
        const modifie = await employesApi.modifier(ligneEnEdition, brouillon);
        setEmployes((precedents) => precedents.map((e) => (e.id === modifie.id ? modifie : e)));
        setLigneEnEdition(null);
      }
      setErreur(null);
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur d'enregistrement.");
    }
  }

  async function mettreALaCorbeille(employe: Employe): Promise<void> {
    if (!window.confirm(`Mettre l'employé "${employe.nom}" à la corbeille ?`)) return;
    try {
      await employesApi.mettreALaCorbeille(employe.id);
      setEmployes((precedents) => precedents.filter((e) => e.id !== employe.id));
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de suppression.");
    }
  }

  async function restaurer(employe: Employe): Promise<void> {
    try {
      await employesApi.restaurer(employe.id);
      setEmployes((precedents) => precedents.filter((e) => e.id !== employe.id));
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de restauration.");
    }
  }

  const colonnesTable = useMemo(
    () => [
      colonnes.accessor("nom", {
        header: "Nom",
        cell: (info) => {
          const employe = info.row.original;
          if (employe.id === ligneEnEdition) {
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
      colonnes.accessor("telephone", {
        header: "Téléphone",
        cell: (info) => {
          const employe = info.row.original;
          if (employe.id === ligneEnEdition) {
            return (
              <input
                aria-label="Téléphone"
                value={brouillon.telephone ?? ""}
                onChange={(e) => setBrouillon((b) => ({ ...b, telephone: e.target.value || null }))}
              />
            );
          }
          return info.getValue() ?? "—";
        },
      }),
      colonnes.accessor("taux_horaire_eur", {
        header: "Taux horaire (€)",
        cell: (info) => {
          const employe = info.row.original;
          if (employe.id === ligneEnEdition) {
            return (
              <input
                aria-label="Taux horaire (€)"
                type="number"
                value={brouillon.taux_horaire_eur ?? ""}
                onChange={(e) =>
                  setBrouillon((b) => ({
                    ...b,
                    taux_horaire_eur: e.target.value === "" ? null : Number(e.target.value),
                  }))
                }
              />
            );
          }
          return info.getValue() ?? "—";
        },
      }),
      colonnes.display({
        id: "actions",
        header: "Actions",
        cell: (info) => {
          const employe = info.row.original;
          if (employe.id === ligneEnEdition) {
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
              <button type="button" onClick={() => restaurer(employe)}>
                Restaurer
              </button>
            );
          }
          return (
            <>
              <button type="button" onClick={() => basculerDetails(employe)}>
                {ligneDetailOuverte === employe.id ? "Fermer" : "Ressources"}
              </button>
              <button type="button" onClick={() => demarrerEdition(employe)}>
                Modifier
              </button>
              <button type="button" onClick={() => mettreALaCorbeille(employe)}>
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
    data: employes,
    columns: colonnesTable,
    getCoreRowModel: getCoreRowModel(),
    getRowId: (employe) => employe.id,
  });

  if (chargement) return <p>Chargement des employés...</p>;

  return (
    <div className="page-employes">
      <div className="page-barre">
        <h2>Employés</h2>
        <div>
          <button type="button" onClick={basculerCorbeille}>
            {corbeille ? "Voir les employés actifs" : "Voir la corbeille"}
          </button>
          {!corbeille && (
            <button type="button" onClick={demarrerCreation} disabled={creationEnCours}>
              Nouvel employé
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
                <input
                  aria-label="Téléphone"
                  value={brouillon.telephone ?? ""}
                  onChange={(e) => setBrouillon((b) => ({ ...b, telephone: e.target.value || null }))}
                />
              </td>
              <td>
                <input
                  aria-label="Taux horaire (€)"
                  type="number"
                  value={brouillon.taux_horaire_eur ?? ""}
                  onChange={(e) =>
                    setBrouillon((b) => ({
                      ...b,
                      taux_horaire_eur: e.target.value === "" ? null : Number(e.target.value),
                    }))
                  }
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
            <Fragment key={ligne.id}>
              <tr>
                {ligne.getVisibleCells().map((cellule) => (
                  <td key={cellule.id}>{flexRender(cellule.column.columnDef.cell, cellule.getContext())}</td>
                ))}
              </tr>
              {ligneDetailOuverte === ligne.original.id && (
                <tr>
                  <td colSpan={4}>
                    <PanneauRessourcesEmploye employe={ligne.original} />
                  </td>
                </tr>
              )}
            </Fragment>
          ))}
          {employes.length === 0 && !creationEnCours && (
            <tr>
              <td colSpan={4}>{corbeille ? "Corbeille vide." : "Aucun employé pour l'instant."}</td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
