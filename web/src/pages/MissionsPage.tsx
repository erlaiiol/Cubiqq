import { createColumnHelper, flexRender, getCoreRowModel, useReactTable } from "@tanstack/react-table";
import { Fragment, useCallback, useEffect, useMemo, useState } from "react";
import { arretsApi } from "../api/arrets";
import { blocsApi } from "../api/blocs";
import { camionsApi } from "../api/camions";
import { ApiError } from "../api/client";
import { employesApi } from "../api/employes";
import { journeesApi } from "../api/journees";
import { lieuxApi } from "../api/lieux";
import { missionsApi } from "../api/missions";
import { tachesApi } from "../api/taches";
import { trajetsApi } from "../api/trajets";
import {
  CategorieFraisTrajet,
  StatutMission,
  TypeTache,
  type Arret,
  type ArretEcriture,
  type Bloc,
  type Camion,
  type Employe,
  type FraisTrajetEcriture,
  type Journee,
  type Lieu,
  type Mission,
  type MissionEcriture,
  type Tache,
  type TacheEcriture,
  type Trajet,
  type TrajetEcriture,
} from "../api/types";

const MISSION_VIDE: MissionEcriture = { nom: "", journee_id: "", employe_ids: [] };
const TRAJET_VIDE: Omit<TrajetEcriture, "mission_id"> = { nom: "", distance_km: null };
const ARRET_VIDE: Omit<ArretEcriture, "trajet_id"> = { libelle: "", rang: 0, lieu_id: null };
const FRAIS_VIDE: FraisTrajetEcriture = {
  categorie: CategorieFraisTrajet.AUTRE,
  montant_eur: 0,
  constate_le: new Date().toISOString().slice(0, 10),
};
const TACHE_VIDE: Omit<TacheEcriture, "trajet_id"> = {
  type_tache: TypeTache.CHARGEMENT,
  rang: 0,
  camion_id: "",
  arret_id: null,
  bloc_ids: [],
  execute_par_id: null,
  debute_le: null,
  termine_le: null,
};

const LIBELLES_STATUT_MISSION: Record<StatutMission, string> = {
  [StatutMission.PLANIFIEE]: "Planifiée",
  [StatutMission.EN_COURS]: "En cours",
  [StatutMission.TERMINEE]: "Terminée",
};

const LIBELLES_TYPE_TACHE: Record<TypeTache, string> = {
  [TypeTache.CHARGEMENT]: "Chargement",
  [TypeTache.DEPOT]: "Dépôt",
  [TypeTache.RECUPERATION]: "Récupération",
  [TypeTache.DECHARGEMENT]: "Déchargement",
};

const LIBELLES_CATEGORIE_FRAIS: Record<CategorieFraisTrajet, string> = {
  [CategorieFraisTrajet.PEAGE]: "Péage",
  [CategorieFraisTrajet.PARKING]: "Parking",
  [CategorieFraisTrajet.AMENDE]: "Amende",
  [CategorieFraisTrajet.AUTRE]: "Autre",
};

function arretRequisPour(type: TypeTache): boolean {
  return type === TypeTache.DEPOT || type === TypeTache.RECUPERATION;
}

interface Ressources {
  journees: Journee[];
  employes: Employe[];
  camions: Camion[];
  blocs: Bloc[];
  lieux: Lieu[];
}

function FormulaireFrais({
  trajetId,
  onCree,
}: {
  trajetId: string;
  onCree: (frais: Awaited<ReturnType<typeof trajetsApi.creerFrais>>) => void;
}) {
  const [brouillon, setBrouillon] = useState(FRAIS_VIDE);
  const [erreur, setErreur] = useState<string | null>(null);

  async function creer(): Promise<void> {
    try {
      const cree = await trajetsApi.creerFrais(trajetId, brouillon);
      onCree(cree);
      setBrouillon(FRAIS_VIDE);
      setErreur(null);
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur d'ajout du frais.");
    }
  }

  return (
    <div>
      {erreur && (
        <p role="alert" className="message-erreur">
          {erreur}
        </p>
      )}
      <div className="editeur-capacites__ligne">
        <select
          aria-label="Catégorie du frais"
          value={brouillon.categorie}
          onChange={(e) => setBrouillon((f) => ({ ...f, categorie: e.target.value as CategorieFraisTrajet }))}
        >
          {Object.values(CategorieFraisTrajet).map((valeur) => (
            <option key={valeur} value={valeur}>
              {LIBELLES_CATEGORIE_FRAIS[valeur]}
            </option>
          ))}
        </select>
        <input
          aria-label="Montant du frais (€)"
          type="number"
          value={brouillon.montant_eur}
          onChange={(e) => setBrouillon((f) => ({ ...f, montant_eur: Number(e.target.value) }))}
        />
        <input
          aria-label="Date du frais"
          type="date"
          value={brouillon.constate_le}
          onChange={(e) => setBrouillon((f) => ({ ...f, constate_le: e.target.value }))}
        />
        <button type="button" onClick={creer}>
          Ajouter
        </button>
      </div>
    </div>
  );
}

function PanneauDetailsTrajet({ trajet, ressources }: { trajet: Trajet; ressources: Ressources }) {
  const [arrets, setArrets] = useState<Arret[]>([]);
  const [taches, setTaches] = useState<Tache[]>([]);
  const [frais, setFrais] = useState<Awaited<ReturnType<typeof trajetsApi.listerFrais>>>([]);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState<string | null>(null);

  const [arretEnEdition, setArretEnEdition] = useState<string | null>(null);
  const [creationArretEnCours, setCreationArretEnCours] = useState(false);
  const [brouillonArret, setBrouillonArret] = useState(ARRET_VIDE);

  const [tacheEnEdition, setTacheEnEdition] = useState<string | null>(null);
  const [creationTacheEnCours, setCreationTacheEnCours] = useState(false);
  const [brouillonTache, setBrouillonTache] = useState(TACHE_VIDE);

  const charger = useCallback(() => {
    setChargement(true);
    Promise.all([arretsApi.lister(), tachesApi.lister(), trajetsApi.listerFrais(trajet.id)])
      .then(([tousArrets, toutesTaches, fraisCharges]) => {
        setArrets(tousArrets.filter((a) => a.trajet_id === trajet.id));
        setTaches(toutesTaches.filter((t) => t.trajet_id === trajet.id));
        setFrais(fraisCharges);
      })
      .catch((exc: unknown) =>
        setErreur(exc instanceof ApiError ? exc.message : "Impossible de charger les détails du trajet."),
      )
      .finally(() => setChargement(false));
  }, [trajet.id]);

  useEffect(() => charger(), [charger]);

  function nomLieu(id: string | null): string {
    if (!id) return "—";
    return ressources.lieux.find((l) => l.id === id)?.nom ?? "(lieu inconnu)";
  }

  function nomCamion(id: string): string {
    return ressources.camions.find((c) => c.id === id)?.nom ?? "(camion inconnu)";
  }

  function nomEmploye(id: string | null): string {
    if (!id) return "—";
    return ressources.employes.find((e) => e.id === id)?.nom ?? "(employé inconnu)";
  }

  function identifiantsBlocs(ids: string[]): string {
    if (ids.length === 0) return "—";
    return ids.map((id) => ressources.blocs.find((b) => b.id === id)?.identifiant ?? "?").join(", ");
  }

  function demarrerCreationArret(): void {
    setArretEnEdition(null);
    setCreationArretEnCours(true);
    setBrouillonArret(ARRET_VIDE);
  }

  function demarrerEditionArret(arret: Arret): void {
    setCreationArretEnCours(false);
    setArretEnEdition(arret.id);
    setBrouillonArret(arret);
  }

  async function enregistrerArret(): Promise<void> {
    try {
      if (creationArretEnCours) {
        const cree = await arretsApi.creer({ ...brouillonArret, trajet_id: trajet.id });
        setArrets((precedents) => [...precedents, cree].sort((a, b) => a.rang - b.rang));
        setCreationArretEnCours(false);
      } else if (arretEnEdition) {
        const modifie = await arretsApi.modifier(arretEnEdition, { ...brouillonArret, trajet_id: trajet.id });
        setArrets((precedents) => precedents.map((a) => (a.id === modifie.id ? modifie : a)));
        setArretEnEdition(null);
      }
      setErreur(null);
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur d'enregistrement de l'arrêt.");
    }
  }

  async function supprimerArret(arret: Arret): Promise<void> {
    if (!window.confirm(`Mettre l'arrêt "${arret.libelle}" à la corbeille ?`)) return;
    try {
      await arretsApi.mettreALaCorbeille(arret.id);
      setArrets((precedents) => precedents.filter((a) => a.id !== arret.id));
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de suppression de l'arrêt.");
    }
  }

  function demarrerCreationTache(): void {
    setTacheEnEdition(null);
    setCreationTacheEnCours(true);
    setBrouillonTache({ ...TACHE_VIDE, camion_id: ressources.camions[0]?.id ?? "" });
  }

  function demarrerEditionTache(tache: Tache): void {
    setCreationTacheEnCours(false);
    setTacheEnEdition(tache.id);
    setBrouillonTache(tache);
  }

  async function enregistrerTache(): Promise<void> {
    try {
      if (creationTacheEnCours) {
        const cree = await tachesApi.creer({ ...brouillonTache, trajet_id: trajet.id });
        setTaches((precedentes) => [...precedentes, cree].sort((a, b) => a.rang - b.rang));
        setCreationTacheEnCours(false);
      } else if (tacheEnEdition) {
        const modifiee = await tachesApi.modifier(tacheEnEdition, { ...brouillonTache, trajet_id: trajet.id });
        setTaches((precedentes) => precedentes.map((t) => (t.id === modifiee.id ? modifiee : t)));
        setTacheEnEdition(null);
      }
      setErreur(null);
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur d'enregistrement de la tâche.");
    }
  }

  async function supprimerTache(tache: Tache): Promise<void> {
    if (!window.confirm("Mettre cette tâche à la corbeille ?")) return;
    try {
      await tachesApi.mettreALaCorbeille(tache.id);
      setTaches((precedentes) => precedentes.filter((t) => t.id !== tache.id));
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de suppression de la tâche.");
    }
  }

  async function telechargerFicheTrajet(): Promise<void> {
    try {
      await trajetsApi.telechargerFichePdf(trajet.id, trajet.nom);
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de génération de la fiche.");
    }
  }

  async function telechargerFicheClient(arret: Arret): Promise<void> {
    try {
      await arretsApi.telechargerFicheClientPdf(arret.id, arret.libelle);
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de génération de la fiche.");
    }
  }

  if (chargement) return <p>Chargement du trajet...</p>;

  return (
    <div className="panneau-details panneau-details--trajet">
      {erreur && (
        <p role="alert" className="message-erreur">
          {erreur}
        </p>
      )}
      <div className="panneau-details__section">
        <button type="button" onClick={telechargerFicheTrajet}>
          Télécharger la fiche trajet (PDF)
        </button>
      </div>

      <div className="panneau-details__section">
        <h4>Arrêts</h4>
        <ul>
          {arrets.map((arret) =>
            arret.id === arretEnEdition ? (
              <li key={arret.id}>
                <input
                  aria-label="Libellé de l'arrêt"
                  value={brouillonArret.libelle}
                  onChange={(e) => setBrouillonArret((a) => ({ ...a, libelle: e.target.value }))}
                />
                <input
                  aria-label="Rang de l'arrêt"
                  type="number"
                  value={brouillonArret.rang}
                  onChange={(e) => setBrouillonArret((a) => ({ ...a, rang: Number(e.target.value) }))}
                />
                <select
                  aria-label="Lieu de l'arrêt"
                  value={brouillonArret.lieu_id ?? ""}
                  onChange={(e) => setBrouillonArret((a) => ({ ...a, lieu_id: e.target.value || null }))}
                >
                  <option value="">— aucun —</option>
                  {ressources.lieux.map((lieu) => (
                    <option key={lieu.id} value={lieu.id}>
                      {lieu.nom}
                    </option>
                  ))}
                </select>
                <button type="button" onClick={enregistrerArret}>
                  Enregistrer
                </button>
                <button type="button" onClick={() => setArretEnEdition(null)}>
                  Annuler
                </button>
              </li>
            ) : (
              <li key={arret.id}>
                [{arret.rang}] {arret.libelle} ({nomLieu(arret.lieu_id)}){" "}
                <button type="button" onClick={() => demarrerEditionArret(arret)}>
                  Modifier
                </button>{" "}
                <button type="button" onClick={() => supprimerArret(arret)}>
                  Supprimer
                </button>{" "}
                <button type="button" onClick={() => telechargerFicheClient(arret)}>
                  Fiche client (PDF)
                </button>
              </li>
            ),
          )}
          {arrets.length === 0 && !creationArretEnCours && <li>Aucun arrêt pour l'instant.</li>}
        </ul>
        {creationArretEnCours ? (
          <div className="editeur-capacites__ligne">
            <input
              aria-label="Libellé de l'arrêt"
              value={brouillonArret.libelle}
              onChange={(e) => setBrouillonArret((a) => ({ ...a, libelle: e.target.value }))}
            />
            <input
              aria-label="Rang de l'arrêt"
              type="number"
              value={brouillonArret.rang}
              onChange={(e) => setBrouillonArret((a) => ({ ...a, rang: Number(e.target.value) }))}
            />
            <select
              aria-label="Lieu de l'arrêt"
              value={brouillonArret.lieu_id ?? ""}
              onChange={(e) => setBrouillonArret((a) => ({ ...a, lieu_id: e.target.value || null }))}
            >
              <option value="">— aucun —</option>
              {ressources.lieux.map((lieu) => (
                <option key={lieu.id} value={lieu.id}>
                  {lieu.nom}
                </option>
              ))}
            </select>
            <button type="button" onClick={enregistrerArret}>
              Enregistrer
            </button>
            <button type="button" onClick={() => setCreationArretEnCours(false)}>
              Annuler
            </button>
          </div>
        ) : (
          <button type="button" onClick={demarrerCreationArret}>
            + Arrêt
          </button>
        )}
      </div>

      <div className="panneau-details__section">
        <h4>Tâches</h4>
        <ul>
          {taches.map((tache) =>
            tache.id === tacheEnEdition ? (
              <li key={tache.id} className="formulaire-tache">
                <select
                  aria-label="Type de tâche"
                  value={brouillonTache.type_tache}
                  onChange={(e) => {
                    const type = e.target.value as TypeTache;
                    setBrouillonTache((t) => ({
                      ...t,
                      type_tache: type,
                      arret_id: arretRequisPour(type) ? t.arret_id : null,
                    }));
                  }}
                >
                  {Object.values(TypeTache).map((valeur) => (
                    <option key={valeur} value={valeur}>
                      {LIBELLES_TYPE_TACHE[valeur]}
                    </option>
                  ))}
                </select>
                <input
                  aria-label="Rang de la tâche"
                  type="number"
                  value={brouillonTache.rang}
                  onChange={(e) => setBrouillonTache((t) => ({ ...t, rang: Number(e.target.value) }))}
                />
                <select
                  aria-label="Camion de la tâche"
                  value={brouillonTache.camion_id}
                  onChange={(e) => setBrouillonTache((t) => ({ ...t, camion_id: e.target.value }))}
                >
                  {ressources.camions.map((camion) => (
                    <option key={camion.id} value={camion.id}>
                      {camion.nom}
                    </option>
                  ))}
                </select>
                {arretRequisPour(brouillonTache.type_tache) && (
                  <select
                    aria-label="Arrêt de la tâche"
                    value={brouillonTache.arret_id ?? ""}
                    onChange={(e) => setBrouillonTache((t) => ({ ...t, arret_id: e.target.value || null }))}
                  >
                    <option value="">— choisir —</option>
                    {arrets.map((arret) => (
                      <option key={arret.id} value={arret.id}>
                        {arret.libelle}
                      </option>
                    ))}
                  </select>
                )}
                <select
                  aria-label="Exécutant de la tâche"
                  value={brouillonTache.execute_par_id ?? ""}
                  onChange={(e) => setBrouillonTache((t) => ({ ...t, execute_par_id: e.target.value || null }))}
                >
                  <option value="">— non assigné —</option>
                  {ressources.employes.map((employe) => (
                    <option key={employe.id} value={employe.id}>
                      {employe.nom}
                    </option>
                  ))}
                </select>
                <button type="button" onClick={enregistrerTache}>
                  Enregistrer
                </button>
                <button type="button" onClick={() => setTacheEnEdition(null)}>
                  Annuler
                </button>
              </li>
            ) : (
              <li key={tache.id}>
                [{tache.rang}] {LIBELLES_TYPE_TACHE[tache.type_tache]} — camion {nomCamion(tache.camion_id)}
                {tache.arret_id && ` — arrêt ${arrets.find((a) => a.id === tache.arret_id)?.libelle ?? "?"}`}
                {tache.bloc_ids.length > 0 && ` — blocs : ${identifiantsBlocs(tache.bloc_ids)}`}
                {tache.execute_par_id && ` — exécuté par ${nomEmploye(tache.execute_par_id)}`}
                {tache.avertissements_stock.length > 0 && (
                  <ul className="liste-avertissements">
                    {tache.avertissements_stock.map((a) => (
                      <li key={a}>{a}</li>
                    ))}
                  </ul>
                )}
                {tache.avertissements_ressources.length > 0 && (
                  <ul className="liste-avertissements">
                    {tache.avertissements_ressources.map((a) => (
                      <li key={a}>{a}</li>
                    ))}
                  </ul>
                )}{" "}
                <button type="button" onClick={() => demarrerEditionTache(tache)}>
                  Modifier
                </button>{" "}
                <button type="button" onClick={() => supprimerTache(tache)}>
                  Supprimer
                </button>
              </li>
            ),
          )}
          {taches.length === 0 && !creationTacheEnCours && <li>Aucune tâche pour l'instant.</li>}
        </ul>
        {creationTacheEnCours ? (
          <div className="editeur-capacites__ligne">
            <select
              aria-label="Type de tâche"
              value={brouillonTache.type_tache}
              onChange={(e) => {
                const type = e.target.value as TypeTache;
                setBrouillonTache((t) => ({
                  ...t,
                  type_tache: type,
                  arret_id: arretRequisPour(type) ? t.arret_id : null,
                }));
              }}
            >
              {Object.values(TypeTache).map((valeur) => (
                <option key={valeur} value={valeur}>
                  {LIBELLES_TYPE_TACHE[valeur]}
                </option>
              ))}
            </select>
            <input
              aria-label="Rang de la tâche"
              type="number"
              value={brouillonTache.rang}
              onChange={(e) => setBrouillonTache((t) => ({ ...t, rang: Number(e.target.value) }))}
            />
            <select
              aria-label="Camion de la tâche"
              value={brouillonTache.camion_id}
              onChange={(e) => setBrouillonTache((t) => ({ ...t, camion_id: e.target.value }))}
            >
              {ressources.camions.map((camion) => (
                <option key={camion.id} value={camion.id}>
                  {camion.nom}
                </option>
              ))}
            </select>
            {arretRequisPour(brouillonTache.type_tache) && (
              <select
                aria-label="Arrêt de la tâche"
                value={brouillonTache.arret_id ?? ""}
                onChange={(e) => setBrouillonTache((t) => ({ ...t, arret_id: e.target.value || null }))}
              >
                <option value="">— choisir —</option>
                {arrets.map((arret) => (
                  <option key={arret.id} value={arret.id}>
                    {arret.libelle}
                  </option>
                ))}
              </select>
            )}
            <button type="button" onClick={enregistrerTache} disabled={ressources.camions.length === 0}>
              Enregistrer
            </button>
            <button type="button" onClick={() => setCreationTacheEnCours(false)}>
              Annuler
            </button>
          </div>
        ) : (
          <button type="button" onClick={demarrerCreationTache} disabled={ressources.camions.length === 0}>
            + Tâche
          </button>
        )}
      </div>

      <div className="panneau-details__section">
        <h4>Frais divers</h4>
        <ul>
          {frais.map((f) => (
            <li key={f.id}>
              [{f.constate_le}] {LIBELLES_CATEGORIE_FRAIS[f.categorie]} — {f.montant_eur.toFixed(2)} €
            </li>
          ))}
          {frais.length === 0 && <li>Aucun frais pour l'instant.</li>}
        </ul>
        <FormulaireFrais trajetId={trajet.id} onCree={(f) => setFrais((precedents) => [f, ...precedents])} />
      </div>
    </div>
  );
}

function PanneauPlanification({
  missionId,
  ressources,
  onPlanifie,
}: {
  missionId: string;
  ressources: Ressources;
  onPlanifie: () => void;
}) {
  const [blocIds, setBlocIds] = useState<string[]>([]);
  const [camionIds, setCamionIds] = useState<string[]>([]);
  const [arrets, setArrets] = useState<string[]>([""]);
  const [enCours, setEnCours] = useState(false);
  const [resultat, setResultat] = useState<string | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);

  function basculerBloc(id: string): void {
    setBlocIds((precedents) => (precedents.includes(id) ? precedents.filter((b) => b !== id) : [...precedents, id]));
  }

  function basculerCamion(id: string): void {
    setCamionIds((precedents) =>
      precedents.includes(id) ? precedents.filter((c) => c !== id) : [...precedents, id],
    );
  }

  function modifierArret(index: number, valeur: string): void {
    setArrets((precedents) => precedents.map((a, i) => (i === index ? valeur : a)));
  }

  async function planifier(): Promise<void> {
    setEnCours(true);
    setErreur(null);
    try {
      const calcul = await missionsApi.planifier(missionId, {
        bloc_ids: blocIds,
        camion_ids_disponibles: camionIds,
        arrets: arrets.filter((a) => a.trim().length > 0),
      });
      setResultat(`Calcul généré (statut : ${calcul.statut}).`);
      onPlanifie();
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de planification automatique.");
    } finally {
      setEnCours(false);
    }
  }

  return (
    <div className="panneau-details__section">
      <h4>Planification automatique</h4>
      {erreur && (
        <p role="alert" className="message-erreur">
          {erreur}
        </p>
      )}
      {resultat && <p>{resultat}</p>}
      <p>Blocs à charger :</p>
      <ul>
        {ressources.blocs.map((bloc) => (
          <li key={bloc.id}>
            <label>
              <input
                type="checkbox"
                checked={blocIds.includes(bloc.id)}
                onChange={() => basculerBloc(bloc.id)}
              />{" "}
              {bloc.identifiant}
            </label>
          </li>
        ))}
      </ul>
      <p>Camions candidats :</p>
      <ul>
        {ressources.camions.map((camion) => (
          <li key={camion.id}>
            <label>
              <input
                type="checkbox"
                checked={camionIds.includes(camion.id)}
                onChange={() => basculerCamion(camion.id)}
              />{" "}
              {camion.nom}
            </label>
          </li>
        ))}
      </ul>
      <p>Arrêts ordonnés :</p>
      {arrets.map((arret, index) => (
        <input
          key={index}
          aria-label={`Arrêt ${index + 1}`}
          value={arret}
          onChange={(e) => modifierArret(index, e.target.value)}
        />
      ))}
      <button type="button" onClick={() => setArrets((precedents) => [...precedents, ""])}>
        + Arrêt
      </button>
      <div>
        <button
          type="button"
          onClick={planifier}
          disabled={enCours || blocIds.length === 0 || camionIds.length === 0}
        >
          Planifier automatiquement
        </button>
      </div>
    </div>
  );
}

function PanneauDetailsMission({ mission, ressources }: { mission: Mission; ressources: Ressources }) {
  const [trajets, setTrajets] = useState<Trajet[]>([]);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState<string | null>(null);
  const [trajetEnEdition, setTrajetEnEdition] = useState<string | null>(null);
  const [creationTrajetEnCours, setCreationTrajetEnCours] = useState(false);
  const [brouillonTrajet, setBrouillonTrajet] = useState(TRAJET_VIDE);
  const [trajetDetailOuvert, setTrajetDetailOuvert] = useState<string | null>(null);

  const charger = useCallback(() => {
    setChargement(true);
    trajetsApi
      .lister()
      .then((tous) => setTrajets(tous.filter((t) => t.mission_id === mission.id)))
      .catch((exc: unknown) =>
        setErreur(exc instanceof ApiError ? exc.message : "Impossible de charger les trajets."),
      )
      .finally(() => setChargement(false));
  }, [mission.id]);

  useEffect(() => charger(), [charger]);

  function demarrerCreationTrajet(): void {
    setTrajetEnEdition(null);
    setCreationTrajetEnCours(true);
    setBrouillonTrajet(TRAJET_VIDE);
  }

  function demarrerEditionTrajet(trajet: Trajet): void {
    setCreationTrajetEnCours(false);
    setTrajetEnEdition(trajet.id);
    setBrouillonTrajet(trajet);
  }

  async function enregistrerTrajet(): Promise<void> {
    try {
      if (creationTrajetEnCours) {
        const cree = await trajetsApi.creer({ ...brouillonTrajet, mission_id: mission.id });
        setTrajets((precedents) => [...precedents, cree]);
        setCreationTrajetEnCours(false);
      } else if (trajetEnEdition) {
        const modifie = await trajetsApi.modifier(trajetEnEdition, { ...brouillonTrajet, mission_id: mission.id });
        setTrajets((precedents) => precedents.map((t) => (t.id === modifie.id ? modifie : t)));
        setTrajetEnEdition(null);
      }
      setErreur(null);
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur d'enregistrement du trajet.");
    }
  }

  async function supprimerTrajet(trajet: Trajet): Promise<void> {
    if (!window.confirm(`Mettre le trajet "${trajet.nom}" à la corbeille ?`)) return;
    try {
      await trajetsApi.mettreALaCorbeille(trajet.id);
      setTrajets((precedents) => precedents.filter((t) => t.id !== trajet.id));
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de suppression du trajet.");
    }
  }

  if (chargement) return <p>Chargement de la mission...</p>;

  return (
    <div className="panneau-details">
      {erreur && (
        <p role="alert" className="message-erreur">
          {erreur}
        </p>
      )}
      {mission.avertissements_ressources.length > 0 && (
        <ul className="liste-avertissements">
          {mission.avertissements_ressources.map((a) => (
            <li key={a}>{a}</li>
          ))}
        </ul>
      )}
      <PanneauPlanification missionId={mission.id} ressources={ressources} onPlanifie={charger} />
      <div className="panneau-details__section">
        <h4>Trajets</h4>
        <ul>
          {trajets.map((trajet) => (
            <li key={trajet.id}>
              {trajetEnEdition === trajet.id ? (
                <>
                  <input
                    aria-label="Nom du trajet"
                    value={brouillonTrajet.nom}
                    onChange={(e) => setBrouillonTrajet((t) => ({ ...t, nom: e.target.value }))}
                  />
                  <input
                    aria-label="Distance du trajet (km)"
                    type="number"
                    value={brouillonTrajet.distance_km ?? ""}
                    onChange={(e) =>
                      setBrouillonTrajet((t) => ({
                        ...t,
                        distance_km: e.target.value === "" ? null : Number(e.target.value),
                      }))
                    }
                  />
                  <button type="button" onClick={enregistrerTrajet}>
                    Enregistrer
                  </button>
                  <button type="button" onClick={() => setTrajetEnEdition(null)}>
                    Annuler
                  </button>
                </>
              ) : (
                <>
                  {trajet.nom} ({trajet.distance_km ?? "?"} km) — {trajet.valeur_totale_eur.toFixed(2)} € —
                  marge {trajet.marge_totale_eur !== null ? `${trajet.marge_totale_eur.toFixed(2)} €` : "—"}{" "}
                  <button
                    type="button"
                    onClick={() => setTrajetDetailOuvert((p) => (p === trajet.id ? null : trajet.id))}
                  >
                    {trajetDetailOuvert === trajet.id ? "Fermer" : "Détails"}
                  </button>{" "}
                  <button type="button" onClick={() => demarrerEditionTrajet(trajet)}>
                    Modifier
                  </button>{" "}
                  <button type="button" onClick={() => supprimerTrajet(trajet)}>
                    Supprimer
                  </button>
                </>
              )}
              {trajetDetailOuvert === trajet.id && (
                <PanneauDetailsTrajet trajet={trajet} ressources={ressources} />
              )}
            </li>
          ))}
          {trajets.length === 0 && !creationTrajetEnCours && <li>Aucun trajet pour l'instant.</li>}
        </ul>
        {creationTrajetEnCours ? (
          <div className="editeur-capacites__ligne">
            <input
              aria-label="Nom du trajet"
              value={brouillonTrajet.nom}
              onChange={(e) => setBrouillonTrajet((t) => ({ ...t, nom: e.target.value }))}
            />
            <input
              aria-label="Distance du trajet (km)"
              type="number"
              value={brouillonTrajet.distance_km ?? ""}
              onChange={(e) =>
                setBrouillonTrajet((t) => ({
                  ...t,
                  distance_km: e.target.value === "" ? null : Number(e.target.value),
                }))
              }
            />
            <button type="button" onClick={enregistrerTrajet}>
              Enregistrer
            </button>
            <button type="button" onClick={() => setCreationTrajetEnCours(false)}>
              Annuler
            </button>
          </div>
        ) : (
          <button type="button" onClick={demarrerCreationTrajet}>
            + Trajet
          </button>
        )}
      </div>
    </div>
  );
}

const colonnes = createColumnHelper<Mission>();

export function MissionsPage() {
  const [missions, setMissions] = useState<Mission[]>([]);
  const [ressources, setRessources] = useState<Ressources>({
    journees: [],
    employes: [],
    camions: [],
    blocs: [],
    lieux: [],
  });
  const [corbeille, setCorbeille] = useState(false);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState<string | null>(null);
  const [ligneEnEdition, setLigneEnEdition] = useState<string | null>(null);
  const [creationEnCours, setCreationEnCours] = useState(false);
  const [brouillon, setBrouillon] = useState<MissionEcriture>(MISSION_VIDE);
  const [ligneDetailOuverte, setLigneDetailOuverte] = useState<string | null>(null);

  const charger = useCallback((vueCorbeille: boolean) => {
    setChargement(true);
    Promise.all([
      missionsApi.lister(vueCorbeille),
      journeesApi.lister(),
      employesApi.lister(),
      camionsApi.lister(),
      blocsApi.lister(),
      lieuxApi.lister(),
    ])
      .then(([missionsChargees, journees, employes, camions, blocs, lieux]) => {
        setMissions(missionsChargees);
        setRessources({ journees, employes, camions, blocs, lieux });
      })
      .catch((exc: unknown) =>
        setErreur(exc instanceof ApiError ? exc.message : "Impossible de charger les missions."),
      )
      .finally(() => setChargement(false));
  }, []);

  useEffect(() => charger(corbeille), [charger, corbeille]);

  function dateJournee(id: string): string {
    return ressources.journees.find((j) => j.id === id)?.date ?? "(journée inconnue)";
  }

  function nomsEmployes(ids: string[]): string {
    if (ids.length === 0) return "—";
    return ids.map((id) => ressources.employes.find((e) => e.id === id)?.nom ?? "?").join(", ");
  }

  function basculerCorbeille(): void {
    setLigneEnEdition(null);
    setCreationEnCours(false);
    setLigneDetailOuverte(null);
    setCorbeille((v) => !v);
  }

  function demarrerEdition(mission: Mission): void {
    setCreationEnCours(false);
    setLigneEnEdition(mission.id);
    setBrouillon(mission);
    setErreur(null);
  }

  function demarrerCreation(): void {
    setLigneEnEdition(null);
    setCreationEnCours(true);
    setBrouillon({
      ...MISSION_VIDE,
      journee_id: ressources.journees[0]?.id ?? "",
    });
    setErreur(null);
  }

  function annuler(): void {
    setLigneEnEdition(null);
    setCreationEnCours(false);
  }

  function basculerDetails(mission: Mission): void {
    setLigneDetailOuverte((precedent) => (precedent === mission.id ? null : mission.id));
  }

  function basculerEmploye(id: string): void {
    setBrouillon((b) => ({
      ...b,
      employe_ids: b.employe_ids.includes(id)
        ? b.employe_ids.filter((e) => e !== id)
        : [...b.employe_ids, id],
    }));
  }

  async function enregistrer(): Promise<void> {
    try {
      if (creationEnCours) {
        const cree = await missionsApi.creer(brouillon);
        setMissions((precedentes) => [...precedentes, cree]);
        setCreationEnCours(false);
      } else if (ligneEnEdition) {
        const modifiee = await missionsApi.modifier(ligneEnEdition, brouillon);
        setMissions((precedentes) => precedentes.map((m) => (m.id === modifiee.id ? modifiee : m)));
        setLigneEnEdition(null);
      }
      setErreur(null);
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur d'enregistrement.");
    }
  }

  async function mettreALaCorbeille(mission: Mission): Promise<void> {
    if (!window.confirm(`Mettre la mission "${mission.nom}" à la corbeille ?`)) return;
    try {
      await missionsApi.mettreALaCorbeille(mission.id);
      setMissions((precedentes) => precedentes.filter((m) => m.id !== mission.id));
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de suppression.");
    }
  }

  async function restaurer(mission: Mission): Promise<void> {
    try {
      await missionsApi.restaurer(mission.id);
      setMissions((precedentes) => precedentes.filter((m) => m.id !== mission.id));
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de restauration.");
    }
  }

  async function demarrer(mission: Mission): Promise<void> {
    try {
      const modifiee = await missionsApi.demarrer(mission.id);
      setMissions((precedentes) => precedentes.map((m) => (m.id === modifiee.id ? modifiee : m)));
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de démarrage.");
    }
  }

  async function cloturer(mission: Mission): Promise<void> {
    try {
      const modifiee = await missionsApi.cloturer(mission.id);
      setMissions((precedentes) => precedentes.map((m) => (m.id === modifiee.id ? modifiee : m)));
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de clôture.");
    }
  }

  const colonnesTable = useMemo(
    () => [
      colonnes.accessor("nom", {
        header: "Nom",
        cell: (info) => {
          const mission = info.row.original;
          if (mission.id === ligneEnEdition) {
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
      colonnes.accessor("journee_id", {
        header: "Journée",
        cell: (info) => {
          const mission = info.row.original;
          if (mission.id === ligneEnEdition) {
            return (
              <select
                aria-label="Journée"
                value={brouillon.journee_id}
                onChange={(e) => setBrouillon((b) => ({ ...b, journee_id: e.target.value }))}
              >
                {ressources.journees.map((journee) => (
                  <option key={journee.id} value={journee.id}>
                    {journee.date}
                  </option>
                ))}
              </select>
            );
          }
          return dateJournee(info.getValue());
        },
      }),
      colonnes.accessor("employe_ids", {
        header: "Employés",
        cell: (info) => {
          const mission = info.row.original;
          if (mission.id === ligneEnEdition) {
            return (
              <ul className="editeur-capacites">
                {ressources.employes.map((employe) => (
                  <li key={employe.id}>
                    <label>
                      <input
                        type="checkbox"
                        checked={brouillon.employe_ids.includes(employe.id)}
                        onChange={() => basculerEmploye(employe.id)}
                      />{" "}
                      {employe.nom}
                    </label>
                  </li>
                ))}
              </ul>
            );
          }
          return nomsEmployes(info.getValue());
        },
      }),
      colonnes.accessor("statut", {
        header: "Statut",
        cell: (info) => LIBELLES_STATUT_MISSION[info.getValue()],
      }),
      colonnes.accessor("valeur_totale_eur", {
        header: "Valeur (€)",
        cell: (info) => info.getValue().toFixed(2),
      }),
      colonnes.accessor("marge_totale_eur", {
        header: "Marge (€)",
        cell: (info) => {
          const valeur = info.getValue();
          return valeur !== null ? valeur.toFixed(2) : "—";
        },
      }),
      colonnes.display({
        id: "actions",
        header: "Actions",
        cell: (info) => {
          const mission = info.row.original;
          if (mission.id === ligneEnEdition) {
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
              <button type="button" onClick={() => restaurer(mission)}>
                Restaurer
              </button>
            );
          }
          return (
            <>
              <button type="button" onClick={() => basculerDetails(mission)}>
                {ligneDetailOuverte === mission.id ? "Fermer" : "Détails"}
              </button>
              <button type="button" onClick={() => demarrerEdition(mission)}>
                Modifier
              </button>
              <button type="button" onClick={() => mettreALaCorbeille(mission)}>
                Supprimer
              </button>
              {mission.statut === StatutMission.PLANIFIEE && (
                <button type="button" onClick={() => demarrer(mission)}>
                  Démarrer
                </button>
              )}
              {mission.statut === StatutMission.EN_COURS && (
                <button type="button" onClick={() => cloturer(mission)}>
                  Clôturer
                </button>
              )}
            </>
          );
        },
      }),
    ],
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [ligneEnEdition, brouillon, corbeille, ligneDetailOuverte, ressources],
  );

  const table = useReactTable({
    data: missions,
    columns: colonnesTable,
    getCoreRowModel: getCoreRowModel(),
    getRowId: (mission) => mission.id,
  });

  if (chargement) return <p>Chargement des missions...</p>;

  return (
    <div className="page-missions">
      <div className="page-barre">
        <h2>Missions</h2>
        <div>
          <button type="button" onClick={basculerCorbeille}>
            {corbeille ? "Voir les missions actives" : "Voir la corbeille"}
          </button>
          {!corbeille && (
            <button
              type="button"
              onClick={demarrerCreation}
              disabled={creationEnCours || ressources.journees.length === 0 || ressources.employes.length === 0}
            >
              Nouvelle mission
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
                  aria-label="Journée"
                  value={brouillon.journee_id}
                  onChange={(e) => setBrouillon((b) => ({ ...b, journee_id: e.target.value }))}
                >
                  {ressources.journees.map((journee) => (
                    <option key={journee.id} value={journee.id}>
                      {journee.date}
                    </option>
                  ))}
                </select>
              </td>
              <td>
                <ul className="editeur-capacites">
                  {ressources.employes.map((employe) => (
                    <li key={employe.id}>
                      <label>
                        <input
                          type="checkbox"
                          checked={brouillon.employe_ids.includes(employe.id)}
                          onChange={() => basculerEmploye(employe.id)}
                        />{" "}
                        {employe.nom}
                      </label>
                    </li>
                  ))}
                </ul>
              </td>
              <td>—</td>
              <td>—</td>
              <td>—</td>
              <td>
                <button type="button" onClick={enregistrer} disabled={brouillon.employe_ids.length === 0}>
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
                  <td colSpan={7}>
                    <PanneauDetailsMission mission={ligne.original} ressources={ressources} />
                  </td>
                </tr>
              )}
            </Fragment>
          ))}
          {missions.length === 0 && !creationEnCours && (
            <tr>
              <td colSpan={7}>{corbeille ? "Corbeille vide." : "Aucune mission pour l'instant."}</td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
