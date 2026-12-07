// Types miroir des schémas Pydantic de `api/schemas.py` — voir
// docs/phase/phase-35-app-web-fondations.md. Tenus à jour manuellement (pas de génération
// automatique depuis l'OpenAPI à ce stade, hors périmètre de cette phase).

// `enum` proscrit par `erasableSyntaxOnly` (voir tsconfig.app.json) — union de littéraux +
// objet `as const` à la place, seule forme entièrement effaçable à la compilation.
export const RoleUtilisateur = {
  ADMIN: "admin",
  RESPONSABLE_LOGISTIQUE: "responsable_logistique",
  EMPLOYE: "employe",
} as const;
export type RoleUtilisateur = (typeof RoleUtilisateur)[keyof typeof RoleUtilisateur];

export interface Utilisateur {
  id: string;
  email: string;
  role: RoleUtilisateur;
  marge_cm: number | null;
  marge_volume_ratio: number | null;
}

export const StatutCamion = {
  EN_SERVICE: "en_service",
  EN_MAINTENANCE: "en_maintenance",
  HORS_SERVICE: "hors_service",
} as const;
export type StatutCamion = (typeof StatutCamion)[keyof typeof StatutCamion];

export interface Essieu {
  position_cm: number;
  charge_max_kg: number;
}

export interface CamionEcriture {
  nom: string;
  longueur_int_cm: number;
  largeur_int_cm: number;
  hauteur_int_cm: number;
  largeur_porte_cm: number;
  hauteur_porte_cm: number;
  poids_max_kg: number;
  statut: StatutCamion;
  contraintes: string[];
  contraintes_essieux: string[];
  essieux: Essieu[];
  volume_utile_m3: number | null;
  cout_par_km_eur: number | null;
  cout_fixe_journalier_eur: number | null;
}

export interface Camion extends CamionEcriture {
  id: string;
  cree_le: string;
  modifie_le: string;
}

export interface ProduitEcriture {
  nom: string;
  poids_unitaire_kg: number;
  longueur_cm: number;
  largeur_cm: number;
  hauteur_cm: number;
  stock_total: number;
  prix_achat_unitaire_eur: number;
  prix_vente_unitaire_eur: number;
}

export interface Produit extends ProduitEcriture {
  id: string;
  supprime_le: string | null;
  cree_le: string;
  modifie_le: string;
}

export interface CapaciteBoite {
  produit_id: string;
  quantite_max: number;
}

export interface BoiteEcriture {
  nom: string;
  longueur_cm: number;
  largeur_cm: number;
  hauteur_cm: number;
  poids_kg: number;
  stock_total: number;
  capacites: CapaciteBoite[];
  prix_unitaire_eur: number;
}

export interface Boite extends BoiteEcriture {
  id: string;
  supprime_le: string | null;
  cree_le: string;
  modifie_le: string;
}

// Valeurs miroir de `engine/models.py::TypeMobilite`.
export const TypeMobilite = {
  CHARIOT_4_ROUES: "chariot_4_roues",
  CHARIOT_2_ROUES: "chariot_2_roues",
  PALETTE: "palette",
  PORTE_MANUELLEMENT: "porte_manuellement",
} as const;
export type TypeMobilite = (typeof TypeMobilite)[keyof typeof TypeMobilite];

// Valeurs miroir de `engine/models.py::FixationContenu`.
export const FixationContenu = {
  FILME: "filme",
  SANGLE: "sangle",
  STABLE_SANS_FIXATION: "stable_sans_fixation",
} as const;
export type FixationContenu = (typeof FixationContenu)[keyof typeof FixationContenu];

// Valeurs miroir de `api/models.py::StatutBloc` — jamais réglable depuis `BlocEcriture`,
// piloté uniquement par les transitions de mission (voir phase 7).
export const StatutBloc = {
  A_LA_MAISON: "a_la_maison",
  EN_MISSION: "en_mission",
  DEPOSE: "depose",
} as const;
export type StatutBloc = (typeof StatutBloc)[keyof typeof StatutBloc];

export interface LigneCompositionBloc {
  produit_id: string;
  quantite: number;
}

export interface LigneCompositionBlocLecture extends LigneCompositionBloc {
  prix_achat_unitaire_eur_au_moment: number;
  prix_vente_unitaire_eur_au_moment: number;
}

export interface BlocEcriture {
  identifiant: string;
  type_mobilite: TypeMobilite;
  longueur_cm: number;
  largeur_cm: number;
  hauteur_cm: number;
  poids_kg: number;
  destination: string;
  orientation_autorisee: boolean;
  empilable: boolean;
  charge_max_supportee_kg: number | null;
  fixation_contenu: FixationContenu;
  contraintes: string[];
  volume_m3: number | null;
  composition: LigneCompositionBloc[];
  camion_id: string | null;
  lieu_id: string | null;
}

export interface Bloc extends Omit<BlocEcriture, "composition"> {
  id: string;
  statut: StatutBloc;
  composition: LigneCompositionBlocLecture[];
  valeur_totale_eur: number;
  supprime_le: string | null;
  cree_le: string;
  modifie_le: string;
}

// Valeurs miroir de `api/models.py::StatutRelationClient`.
export const StatutRelationClient = {
  BONNE: "bonne",
  NEUTRE: "neutre",
  DIFFICILE: "difficile",
  A_RISQUE: "a_risque",
} as const;
export type StatutRelationClient = (typeof StatutRelationClient)[keyof typeof StatutRelationClient];

export interface ClientEcriture {
  nom: string;
  contact_nom: string | null;
  contact_telephone: string | null;
  delai_paiement_jours: number | null;
  remise_pourcentage: number | null;
  tarif_negocie_note: string | null;
}

export interface Client extends ClientEcriture {
  id: string;
  statut_relation: StatutRelationClient | null;
  supprime_le: string | null;
  cree_le: string;
  modifie_le: string;
}

export interface EmployeRencontre {
  employe_id: string;
  employe_nom: string;
  nb_taches: number;
}

export interface HistoriqueClient {
  valeur_totale_eur: number;
  nb_livraisons: number;
  valeur_six_derniers_mois_eur: number;
  valeur_six_mois_precedents_eur: number;
  employes_rencontres: EmployeRencontre[];
  marge_totale_eur: number | null;
}

export interface LieuEcriture {
  nom: string;
  adresse: string | null;
  latitude: number | null;
  longitude: number | null;
  client_id: string | null;
  hauteur_quai_cm: number | null;
  horaire_livraison_debut: string | null;
  horaire_livraison_fin: string | null;
  tonnage_max_kg: number | null;
  gabarit_max_hauteur_cm: number | null;
  gabarit_max_largeur_cm: number | null;
  type_restriction_circulation: string | null;
  zone_faible_emission: boolean | null;
}

export interface Lieu extends LieuEcriture {
  id: string;
  supprime_le: string | null;
  cree_le: string;
  modifie_le: string;
}

// Valeurs miroir de `api/models.py::CategorieObservationClient`.
export const CategorieObservationClient = {
  QUALITE: "qualite",
  DEFAUT: "defaut",
  COMPORTEMENT: "comportement",
  AUTRE: "autre",
} as const;
export type CategorieObservationClient =
  (typeof CategorieObservationClient)[keyof typeof CategorieObservationClient];

export interface ObservationClientEcriture {
  categorie: CategorieObservationClient;
  score: number | null;
  constate_le: string;
  texte: string;
  mission_id: string | null;
  // Rattachement fin à une tâche (voir docs/phase/phase-41-capture-terrain-validation-qr.md) —
  // permet au QR-pointeur d'un trajet de retrouver précisément les observations en attente ;
  // renseigné automatiquement côté serveur pour une saisie terrain `EMPLOYE`.
  tache_id: string | null;
  employe_id: string | null;
}

export interface ObservationClient extends ObservationClientEcriture {
  id: string;
  client_id: string;
  cree_par_id: string;
  cree_le: string;
  // Workflow brouillon → validé/rejeté (voir
  // docs/phase/phase-41-capture-terrain-validation-qr.md).
  statut: StatutValidationTerrain;
  valide_par_id: string | null;
  valide_le: string | null;
  commentaire_rejet: string | null;
}

// Valeurs miroir de `api/models.py::CategorieObservationLieu`.
export const CategorieObservationLieu = {
  QUALITE: "qualite",
  DEFAUT: "defaut",
  AUTRE: "autre",
} as const;
export type CategorieObservationLieu =
  (typeof CategorieObservationLieu)[keyof typeof CategorieObservationLieu];

export interface ObservationLieuEcriture {
  categorie: CategorieObservationLieu;
  constate_le: string;
  texte: string;
  mission_id: string | null;
  // Voir `ObservationClientEcriture.tache_id` ci-dessus.
  tache_id: string | null;
}

export interface ObservationLieu extends ObservationLieuEcriture {
  id: string;
  lieu_id: string;
  cree_par_id: string;
  cree_le: string;
  statut: StatutValidationTerrain;
  valide_par_id: string | null;
  valide_le: string | null;
  commentaire_rejet: string | null;
}

export interface JourneeEcriture {
  date: string;
}

export interface Journee extends JourneeEcriture {
  id: string;
  supprime_le: string | null;
  cree_le: string;
  modifie_le: string;
}

export interface EmployeEcriture {
  nom: string;
  telephone: string | null;
  taux_horaire_eur: number | null;
}

export interface Employe extends EmployeEcriture {
  id: string;
  supprime_le: string | null;
  cree_le: string;
  modifie_le: string;
}

export interface HabiliteEmployeEcriture {
  libelle: string;
  expire_le: string | null;
}

export interface HabiliteEmploye extends HabiliteEmployeEcriture {
  id: string;
  employe_id: string;
  cree_le: string;
}

export interface IndisponibiliteEmployeEcriture {
  debut_le: string;
  fin_le: string;
  motif: string | null;
}

export interface IndisponibiliteEmploye extends IndisponibiliteEmployeEcriture {
  id: string;
  employe_id: string;
  cree_le: string;
}

// Valeurs miroir de `api/models.py::StatutMission`.
export const StatutMission = {
  PLANIFIEE: "planifiee",
  EN_COURS: "en_cours",
  TERMINEE: "terminee",
} as const;
export type StatutMission = (typeof StatutMission)[keyof typeof StatutMission];

export interface MissionEcriture {
  nom: string;
  journee_id: string;
  employe_ids: string[];
}

export interface Mission extends MissionEcriture {
  id: string;
  statut: StatutMission;
  supprime_le: string | null;
  cree_le: string;
  modifie_le: string;
  valeur_totale_eur: number;
  avertissements_ressources: string[];
  marge_totale_eur: number | null;
}

export interface TrajetEcriture {
  mission_id: string;
  nom: string;
  distance_km: number | null;
}

export interface Trajet extends TrajetEcriture {
  id: string;
  supprime_le: string | null;
  cree_le: string;
  modifie_le: string;
  valeur_totale_eur: number;
  marge_totale_eur: number | null;
}

// Valeurs miroir de `api/models.py::CategorieFraisTrajet`.
export const CategorieFraisTrajet = {
  PEAGE: "peage",
  PARKING: "parking",
  AMENDE: "amende",
  AUTRE: "autre",
} as const;
export type CategorieFraisTrajet = (typeof CategorieFraisTrajet)[keyof typeof CategorieFraisTrajet];

export interface FraisTrajetEcriture {
  categorie: CategorieFraisTrajet;
  montant_eur: number;
  constate_le: string;
}

export interface FraisTrajet extends FraisTrajetEcriture {
  id: string;
  trajet_id: string;
  cree_le: string;
}

export interface ArretEcriture {
  trajet_id: string;
  libelle: string;
  rang: number;
  lieu_id: string | null;
}

export interface Arret extends ArretEcriture {
  id: string;
  supprime_le: string | null;
  cree_le: string;
  modifie_le: string;
}

// Valeurs miroir de `api/models.py::TypeTache`.
export const TypeTache = {
  CHARGEMENT: "chargement",
  DEPOT: "depot",
  RECUPERATION: "recuperation",
  DECHARGEMENT: "dechargement",
} as const;
export type TypeTache = (typeof TypeTache)[keyof typeof TypeTache];

export interface TacheEcriture {
  trajet_id: string;
  type_tache: TypeTache;
  rang: number;
  camion_id: string;
  arret_id: string | null;
  bloc_ids: string[];
  execute_par_id: string | null;
  debute_le: string | null;
  termine_le: string | null;
}

export interface Tache extends TacheEcriture {
  id: string;
  supprime_le: string | null;
  cree_le: string;
  modifie_le: string;
  avertissements_stock: string[];
  avertissements_ressources: string[];
  cout_horaire_execution_eur: number | null;
  cout_camion_par_km_eur: number | null;
  cout_camion_fixe_journalier_eur: number | null;
}

export interface PlanificationMissionDemande {
  bloc_ids: string[];
  camion_ids_disponibles: string[];
  arrets: string[];
}

// Sous-ensemble de `CalculLecture` — seuls les champs utiles au message de confirmation après
// une planification automatique sont repris ici (`resultat` porte le détail du placement 3D,
// hors périmètre de la page Missions, voir `CalculLecture`/`CalculsPage.tsx` pour la vue
// complète).
export interface Calcul {
  id: string;
  statut: string;
  mission_id: string | null;
  camion_ids: string[];
  bloc_ids: string[];
  cree_le: string;
}

export interface EtapeChargementLecture {
  libelle: string;
  arret_id: string | null;
  blocs_a_bord: string[];
}

/** Un seul plan de chargement (par camion) au sein d'un calcul — voir
 * `api/engine_adapters.py::construire_resultat_calcul`. `positions`/`sequence_chargement`/
 * `explications` ne sont pas repris ici : non utilisés par la vue web (lecture seule, pas le
 * rejeu 3D complet réservé à Flutter, voir docs/phase/phase-36-app-web-parite-manager.md). */
export interface PlanCamionLecture {
  faisable: boolean;
  ordre_chargement: string[];
  couleurs: Record<string, string>;
  alertes: string[];
  avertissements: string[];
  etapes: EtapeChargementLecture[];
}

export interface ResultatCalcul {
  affectation: Record<string, string>;
  blocs_non_affectes: string[];
  camions_utilises: string[];
  alertes_affectation: string[];
  plans: Record<string, PlanCamionLecture>;
}

export interface CalculLecture extends Calcul {
  marge_cm: number;
  marge_volume_ratio: number;
  resultat: ResultatCalcul;
}

export interface CompteProvisionneEcriture {
  libelle: string | null;
  duree_expiration_jours: number;
}

export interface CompteProvisionneLecture {
  id: string;
  libelle: string | null;
  statut: "actif" | "revoque" | "expire";
  expire_le: string | null;
  revoque_le: string | null;
  cree_le: string;
}

export interface SecretsCompteProvisionneLecture {
  identifiant: string;
  mot_de_passe: string;
  lien_connexion: string;
}

export interface CompteProvisionneCreeLecture {
  compte: CompteProvisionneLecture;
  secrets: SecretsCompteProvisionneLecture;
}

export interface StatistiqueJournee {
  date: string;
  nb_missions: number;
  valeur_totale_eur: number;
  poids_total_kg: number;
}

export interface StatistiqueCamion {
  camion_id: string;
  camion_nom: string;
  nb_etapes: number;
  taux_remplissage_poids_moyen: number;
  taux_remplissage_volume_moyen: number;
}

export interface StatistiquesComptables {
  par_journee: StatistiqueJournee[];
  par_camion: StatistiqueCamion[];
}

// Valeurs miroir de `api/models.py::StatutValidationTerrain` (voir
// docs/phase/phase-40-declaration-perte-produit.md).
export const StatutValidationTerrain = {
  DECLAREE: "declaree",
  VALIDEE: "validee",
  REJETEE: "rejetee",
} as const;
export type StatutValidationTerrain =
  (typeof StatutValidationTerrain)[keyof typeof StatutValidationTerrain];

export interface LigneDeclarationPerte {
  produit_id: string;
  quantite_perdue: number;
}

export interface LigneDeclarationPerteLecture extends LigneDeclarationPerte {
  prix_achat_unitaire_eur_au_moment: number | null;
}

export interface DeclarationPerteEcriture {
  tache_id: string;
  lignes: LigneDeclarationPerte[];
}

export interface DeclarationPerteLecture {
  id: string;
  entreprise_id: string;
  tache_id: string;
  lignes: LigneDeclarationPerteLecture[];
  statut: StatutValidationTerrain;
  declare_par_id: string;
  declare_le: string;
  valide_par_id: string | null;
  valide_le: string | null;
  commentaire_rejet: string | null;
  cout_total_eur: number | null;
}

export interface DeclarationPerteRejetEcriture {
  commentaire_rejet?: string | null;
}

// Valeurs miroir de `api/models.py::CategorieIncidentOperationnel`.
export const CategorieIncidentOperationnel = {
  RETARD: "retard",
  DOMMAGE: "dommage",
  ACCIDENT: "accident",
  AUTRE: "autre",
} as const;
export type CategorieIncidentOperationnel =
  (typeof CategorieIncidentOperationnel)[keyof typeof CategorieIncidentOperationnel];

export interface IncidentOperationnelEcriture {
  categorie: CategorieIncidentOperationnel;
  constate_le: string;
  texte: string;
  cout_estime_eur: number | null;
  mission_id: string | null;
  trajet_id: string | null;
  tache_id: string | null;
  camion_id: string | null;
  bloc_id: string | null;
}

export interface IncidentOperationnelLecture extends IncidentOperationnelEcriture {
  id: string;
  supprime_le: string | null;
  cree_par_id: string;
  cree_le: string;
  // Workflow brouillon → validé/rejeté (voir
  // docs/phase/phase-41-capture-terrain-validation-qr.md) — axe orthogonal à `supprime_le`
  // ci-dessus (corbeille), jamais fusionné.
  statut: StatutValidationTerrain;
  valide_par_id: string | null;
  valide_le: string | null;
  commentaire_rejet: string | null;
}

// `GET /trajets/{id}/a-valider` (voir docs/phase/phase-41-capture-terrain-validation-qr.md) —
// agrège les quatre types de capture terrain `DECLAREE` rattachés à un trajet ; c'est l'écran
// ouvert par le scan du QR pointeur affiché sur le mobile de l'employé à la clôture du trajet.
export interface TrajetAValiderLecture {
  observations_client: ObservationClient[];
  observations_lieu: ObservationLieu[];
  incidents: IncidentOperationnelLecture[];
  declarations_perte: DeclarationPerteLecture[];
}
