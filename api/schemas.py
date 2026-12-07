"""Schémas Pydantic d'entrée et de sortie de l'API — jamais de retour direct d'un modèle ORM
interne (voir development-rules.md).
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import date, datetime, time

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from api.models import (
    CategorieFraisTrajet,
    CategorieIncidentOperationnel,
    CategorieObservationClient,
    CategorieObservationLieu,
    RoleUtilisateur,
    StatutBloc,
    StatutCalcul,
    StatutCamion,
    StatutMission,
    StatutRelationClient,
    StatutValidationTerrain,
    TypeEntitePieceJointe,
    TypeTache,
)
from engine.models import FixationContenu, TypeMobilite


class UtilisateurCreation(BaseModel):
    """Réutilisé par `scripts/creer_utilisateur.py` pour valider les identifiants avant
    création — aucun endpoint de l'API ne l'expose (voir
    [phase 12](../docs/phase/phase-12-securite-fiabilite.md) : pas d'inscription
    libre-service). Restreint au bootstrap du tout premier compte `ADMIN` depuis la
    [phase 24](../docs/phase/phase-24-multi-tenant-fondations.md) — la création d'un compte
    `RESPONSABLE_LOGISTIQUE` passe désormais par l'API admin (voir
    [phase 25](../docs/phase/phase-25-api-admin-entreprises.md)).
    """

    email: EmailStr
    mot_de_passe: str = Field(min_length=8)


class UtilisateurLecture(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    role: RoleUtilisateur
    marge_cm: float | None
    marge_volume_ratio: float | None


class PreferencesEcriture(BaseModel):
    """Marge de sécurité personnalisée (voir [phase 1](../docs/phase/phase-1-modele-donnees.md))
    — `None` réinitialise vers les valeurs par défaut du moteur.
    """

    marge_cm: float | None = Field(default=None, ge=0)
    marge_volume_ratio: float | None = Field(default=None, gt=0, le=1)


class Jeton(BaseModel):
    access_token: str
    token_type: str = "bearer"


class EntrepriseCreation(BaseModel):
    nom: str = Field(min_length=1, max_length=120)


class EntrepriseLecture(BaseModel):
    """Vue admin d'une entreprise cliente (voir
    [phase 25](../docs/phase/phase-25-api-admin-entreprises.md)) — jamais le logo (binaire,
    hors sujet ici), `nombre_comptes` calculé, pas stocké.
    """

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nom: str
    actif: bool
    cree_le: datetime
    nombre_comptes: int


class PremierCompteLecture(BaseModel):
    """Identifiant/mot de passe en clair du premier compte manager, renvoyés **une seule
    fois** à la création de l'entreprise — jamais récupérables après coup (voir
    [phase 25](../docs/phase/phase-25-api-admin-entreprises.md))."""

    identifiant: str
    mot_de_passe: str


class EntrepriseCreeeLecture(BaseModel):
    entreprise: EntrepriseLecture
    premier_compte: PremierCompteLecture


class CompteProvisionneEcriture(BaseModel):
    """Voir [phase 26](../docs/phase/phase-26-comptes-equipe-multi-tenant.md) — la distinction
    permanent/intérimaire se fait uniquement via `duree_expiration_jours` (1 jour pour un
    intérimaire d'un jour, 90 pour un poste régulier), jamais un rôle ou champ dédié.
    """

    libelle: str | None = Field(default=None, max_length=120)
    duree_expiration_jours: int = Field(gt=0, le=365)


class CompteProvisionneLecture(BaseModel):
    """Vue manager d'un compte `EMPLOYE` provisionné — jamais le secret en clair (identifiant
    régénérable, mais mot de passe/jeton non récupérables après la création, voir
    [phase 26](../docs/phase/phase-26-comptes-equipe-multi-tenant.md))."""

    id: uuid.UUID
    libelle: str | None
    statut: str
    expire_le: datetime | None
    revoque_le: datetime | None
    cree_le: datetime


class SecretsCompteProvisionneLecture(BaseModel):
    """Identifiant/mot de passe/lien de connexion en clair, renvoyés **une seule fois** à la
    création du compte — jamais récupérables après coup (voir
    [phase 26](../docs/phase/phase-26-comptes-equipe-multi-tenant.md))."""

    identifiant: str
    mot_de_passe: str
    lien_connexion: str


class CompteProvisionneCreeLecture(BaseModel):
    compte: CompteProvisionneLecture
    secrets: SecretsCompteProvisionneLecture


class Essieu(BaseModel):
    """Voir `engine.models.Essieu` — jamais une contrainte bloquante, seulement une préférence
    d'optimisation et un avertissement informatif (voir
    [phase 9](../docs/phase/phase-9-optimisations-avancees.md)).
    """

    position_cm: float = Field(ge=0)
    charge_max_kg: float = Field(gt=0)


class CamionEcriture(BaseModel):
    nom: str = Field(min_length=1, max_length=120)
    longueur_int_cm: float = Field(gt=0)
    largeur_int_cm: float = Field(gt=0)
    hauteur_int_cm: float = Field(gt=0)
    largeur_porte_cm: float = Field(gt=0)
    hauteur_porte_cm: float = Field(gt=0)
    poids_max_kg: float = Field(gt=0)
    # Voir [phase 31](../docs/phase/phase-31-aptitude-disponibilite-ressources.md) — un
    # simple réglage manuel du gestionnaire, pas une transition pilotée par le serveur
    # (contrairement à `Mission.statut`/`Bloc.statut`), donc directement modifiable ici.
    statut: StatutCamion = StatutCamion.EN_SERVICE
    contraintes: list[str] = Field(default_factory=list)
    contraintes_essieux: list[str] = Field(default_factory=list)
    essieux: list[Essieu] = Field(default_factory=list)
    volume_utile_m3: float | None = Field(default=None, gt=0)
    # Coûts d'exploitation courants (voir
    # [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md)) — jamais lus en direct par
    # le calcul de marge, seulement figés sur une `Tache` au moment de son exécution.
    cout_par_km_eur: float | None = Field(default=None, ge=0)
    cout_fixe_journalier_eur: float | None = Field(default=None, ge=0)


class CamionLecture(CamionEcriture):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    cree_le: datetime
    modifie_le: datetime


class LigneCompositionBloc(BaseModel):
    """Une ligne de la composition d'un bloc : `quantite` unités de `produit_id` (voir
    [phase 17](../docs/phase/phase-17-produits-et-boites.md)). Utilisée à la fois sur
    `BlocEcriture.composition` et comme entrée de `POST /blocs/estimer-composition`.
    """

    produit_id: uuid.UUID
    quantite: int = Field(gt=0)


class LigneCompositionBlocLecture(LigneCompositionBloc):
    """Une ligne de composition telle que renvoyée en lecture : porte en plus le couple prix
    d'achat/de vente figé au moment de l'écriture (voir
    [phase 30](../docs/phase/phase-30-historisation-prix.md)/
    [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md)) — jamais fourni par le
    client, capturé côté serveur dans `api/routers/blocs.py`.
    """

    prix_achat_unitaire_eur_au_moment: float = Field(ge=0)
    prix_vente_unitaire_eur_au_moment: float = Field(ge=0)


class BlocEcriture(BaseModel):
    identifiant: str = Field(min_length=1, max_length=120)
    type_mobilite: TypeMobilite
    longueur_cm: float = Field(gt=0)
    largeur_cm: float = Field(gt=0)
    hauteur_cm: float = Field(gt=0)
    poids_kg: float = Field(ge=0)
    destination: str = Field(min_length=1, max_length=120)
    orientation_autorisee: bool
    empilable: bool
    charge_max_supportee_kg: float | None = Field(default=None, ge=0)
    fixation_contenu: FixationContenu
    contraintes: list[str] = Field(default_factory=list)
    volume_m3: float | None = Field(default=None, gt=0)
    # Composition déclarative (voir [phase 17](../docs/phase/phase-17-produits-et-boites.md)) —
    # sert uniquement à pré-remplir longueur_cm/largeur_cm/hauteur_cm/poids_kg ci-dessus via
    # `POST /blocs/estimer-composition` (voir engine/composition.py), jamais une source de
    # vérité recalculée côté serveur à l'enregistrement : ces champs restent toujours éditables
    # manuellement, indépendamment de la composition déclarée.
    # `Sequence` plutôt que `list` : `BlocLecture` surcharge ce champ avec un type de ligne plus
    # riche (`LigneCompositionBlocLecture`) — `list` est invariant en mypy, `Sequence` covariant,
    # seul moyen propre de typer cette surcharge sans `type: ignore`.
    composition: Sequence[LigneCompositionBloc] = Field(default_factory=list)
    camion_id: uuid.UUID | None = None
    # Rattachement optionnel à un Lieu formel (voir
    # [phase 28](../docs/phase/phase-28-clients-contraintes-trajet.md)) — `destination`
    # ci-dessus reste utilisable en secours tant qu'aucun Lieu n'a été créé.
    lieu_id: uuid.UUID | None = None
    # `statut` n'est jamais réglable ici (même principe que `Mission.statut`) — uniquement
    # piloté par les transitions de mission (voir
    # [phase 7](../docs/phase/phase-7-cycle-vie-blocs.md)).


class BlocLecture(BlocEcriture):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    statut: StatutBloc
    supprime_le: datetime | None
    cree_le: datetime
    modifie_le: datetime
    # Surcharge le type hérité de `BlocEcriture.composition` : chaque ligne persistée porte en
    # plus son prix figé (voir [phase 30](../docs/phase/phase-30-historisation-prix.md)).
    composition: Sequence[LigneCompositionBlocLecture] = Field(default_factory=list)
    # Calculé par le routeur à partir de `composition` (voir
    # [phase 20](../docs/phase/phase-20-prix-produits-boites-valorisation.md)), jamais persisté —
    # même précédent que `TacheLecture.avertissements_stock` (phase 18).
    valeur_totale_eur: float = 0.0


class ProduitEcriture(BaseModel):
    """Voir [phase 17](../docs/phase/phase-17-produits-et-boites.md) — dimensions/poids
    toujours unitaires, indépendamment de tout conditionnement en boîte."""

    nom: str = Field(min_length=1, max_length=120)
    poids_unitaire_kg: float = Field(ge=0)
    longueur_cm: float = Field(gt=0)
    largeur_cm: float = Field(gt=0)
    hauteur_cm: float = Field(gt=0)
    stock_total: int = Field(ge=0)
    # Distincts depuis [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md) — un seul
    # champ avant ne permettait aucune marge commerciale.
    prix_achat_unitaire_eur: float = Field(ge=0)
    prix_vente_unitaire_eur: float = Field(ge=0)


class ProduitLecture(ProduitEcriture):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    supprime_le: datetime | None
    cree_le: datetime
    modifie_le: datetime


class CapaciteBoite(BaseModel):
    """Combien d'unités de `produit_id` une boîte peut contenir (voir
    [phase 17](../docs/phase/phase-17-produits-et-boites.md)) — déclarée côté boîte. Même
    précédent que `Essieu` : un objet de valeur embarqué, pas une paire Ecriture/Lecture séparée.
    `from_attributes=True` : contrairement à `essieux` (JSONB, simples dicts), `BoiteORM.capacites`
    est une vraie relation ORM (`BoiteProduitORM`), donc lue par attribut à la sortie.
    """

    model_config = ConfigDict(from_attributes=True)

    produit_id: uuid.UUID
    quantite_max: int = Field(gt=0)


class BoiteEcriture(BaseModel):
    nom: str = Field(min_length=1, max_length=120)
    longueur_cm: float = Field(gt=0)
    largeur_cm: float = Field(gt=0)
    hauteur_cm: float = Field(gt=0)
    poids_kg: float = Field(ge=0)
    stock_total: int = Field(ge=0)
    capacites: list[CapaciteBoite] = Field(default_factory=list)
    prix_unitaire_eur: float = Field(ge=0)


class BoiteLecture(BoiteEcriture):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    supprime_le: datetime | None
    cree_le: datetime
    modifie_le: datetime


class EstimationCompositionEntree(BaseModel):
    """Entrée de `POST /blocs/estimer-composition` (voir
    [phase 17](../docs/phase/phase-17-produits-et-boites.md))."""

    composition: list[LigneCompositionBloc] = Field(min_length=1)
    # Exclut la composition déjà enregistrée de ce bloc du calcul du stock de boîtes utilisé
    # ailleurs (voir `api/composition.py`) — cas de l'édition d'un bloc existant, pour ne pas se
    # compter soi-même en double.
    bloc_id_exclu: uuid.UUID | None = None


class AllocationBoiteLecture(BaseModel):
    boite_id: uuid.UUID
    produit_id: uuid.UUID
    nombre_boites: int


class EstimationCompositionSortie(BaseModel):
    longueur_cm: float
    largeur_cm: float
    hauteur_cm: float
    poids_kg: float
    allocations: list[AllocationBoiteLecture]
    avertissements: list[str]


class ClientEcriture(BaseModel):
    """Voir [phase 28](../docs/phase/phase-28-clients-contraintes-trajet.md)."""

    nom: str = Field(min_length=1, max_length=120)
    contact_nom: str | None = Field(default=None, max_length=120)
    contact_telephone: str | None = Field(default=None, max_length=30)
    delai_paiement_jours: int | None = Field(default=None, ge=0)
    remise_pourcentage: float | None = Field(default=None, ge=0, le=100)
    tarif_negocie_note: str | None = Field(default=None, max_length=255)


class ClientLecture(ClientEcriture):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    # Calculé + jugement humain combinés (voir
    # [phase 29](../docs/phase/phase-29-historique-valeur-client.md)) — ajusté via
    # `PATCH /clients/{id}/statut-relation`, jamais via `ClientEcriture` (un `PUT` complet ne
    # doit pas pouvoir l'écraser silencieusement s'il n'est pas renvoyé).
    statut_relation: StatutRelationClient | None = None
    supprime_le: datetime | None
    cree_le: datetime
    modifie_le: datetime


class ClientStatutRelationEcriture(BaseModel):
    """Voir [phase 29](../docs/phase/phase-29-historique-valeur-client.md) —
    `PATCH /clients/{id}/statut-relation` : ajustable indépendamment du reste de la fiche
    client, sans repasser par un `PUT` complet."""

    statut_relation: StatutRelationClient | None = None


class EmployeRencontreLecture(BaseModel):
    """Un employé ayant réellement exécuté au moins une tâche de dépôt/récupération à un Lieu
    du client (voir [phase 29](../docs/phase/phase-29-historique-valeur-client.md)) —
    dérivé de `Tache.execute_par_id`, jamais de `Mission.employes` (qui listerait tous les
    employés de la mission, pas seulement ceux ayant rencontré ce client précis)."""

    employe_id: uuid.UUID
    employe_nom: str
    nb_taches: int


class HistoriqueClientLecture(BaseModel):
    """`GET /clients/{id}/historique` — entièrement dérivé des missions/tâches déjà
    persistées, aucune valeur stockée (voir
    [phase 29](../docs/phase/phase-29-historique-valeur-client.md))."""

    valeur_totale_eur: float
    nb_livraisons: int
    # Fenêtre glissante de comparaison (~6 mois) — voir `api/historique_client.py`.
    valeur_six_derniers_mois_eur: float
    valeur_six_mois_precedents_eur: float
    employes_rencontres: list[EmployeRencontreLecture]
    # Marge dérivée (voir [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md)) —
    # `None` pour un compte `employe` (donnée sensible, dérivée du taux horaire des employés,
    # garde-fou serveur explicite dans `api/routers/clients.py`), jamais juste omise côté UI.
    marge_totale_eur: float | None


class LieuEcriture(BaseModel):
    """Voir [phase 28](../docs/phase/phase-28-clients-contraintes-trajet.md) — les contraintes
    d'accès sont toujours informatives (jamais bloquantes pour le moteur de placement).
    """

    nom: str = Field(min_length=1, max_length=120)
    adresse: str | None = Field(default=None, max_length=255)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    client_id: uuid.UUID | None = None
    hauteur_quai_cm: float | None = Field(default=None, gt=0)
    horaire_livraison_debut: time | None = None
    horaire_livraison_fin: time | None = None
    tonnage_max_kg: float | None = Field(default=None, gt=0)
    gabarit_max_hauteur_cm: float | None = Field(default=None, gt=0)
    gabarit_max_largeur_cm: float | None = Field(default=None, gt=0)
    type_restriction_circulation: str | None = Field(default=None, max_length=120)
    zone_faible_emission: bool | None = None


class LieuLecture(LieuEcriture):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    supprime_le: datetime | None
    cree_le: datetime
    modifie_le: datetime


class RejetEcriture(BaseModel):
    """Commentaire optionnel de rejet — partagé par les quatre entités concernées par le
    workflow `DECLAREE`/`VALIDEE`/`REJETEE` (voir
    [phase 41](../docs/phase/phase-41-capture-terrain-validation-qr.md)) : Observation Client,
    Observation Lieu, Incident Opérationnel (ci-dessous) et Déclaration de Perte
    (`DeclarationPerteRejetEcriture`, phase 40, laissée telle quelle pour ne pas retoucher un
    routeur déjà en production)."""

    commentaire_rejet: str | None = Field(default=None, max_length=1000)


class ObservationClientEcriture(BaseModel):
    """Un constat daté et catégorisé — jamais un simple champ "notes" (voir
    development-rules.md, "Modéliser pour l'accumulation")."""

    categorie: CategorieObservationClient
    score: int | None = Field(default=None, ge=1, le=5)
    constate_le: date
    texte: str = Field(min_length=1, max_length=1000)
    mission_id: uuid.UUID | None = None
    # Rattachement fin à une tâche (voir
    # [phase 41](../docs/phase/phase-41-capture-terrain-validation-qr.md)) — permet au
    # QR-pointeur d'un trajet de retrouver précisément les observations en attente ; jamais
    # restreint à un type de tâche particulier (contrairement à `DeclarationPerteEcriture`), une
    # observation n'étant pas liée à la composition/au stock d'un dépôt/une récupération.
    tache_id: uuid.UUID | None = None
    # Affinité employé↔client (voir
    # [phase 29](../docs/phase/phase-29-historique-valeur-client.md)) — une observation
    # `COMPORTEMENT` avec cet employé renseigné capture "tel employé s'entend bien avec ce
    # client", pas une nouvelle entité dédiée.
    employe_id: uuid.UUID | None = None


class ObservationClientLecture(ObservationClientEcriture):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    client_id: uuid.UUID
    cree_par_id: uuid.UUID
    cree_le: datetime
    # Workflow brouillon → validé/rejeté (voir
    # [phase 41](../docs/phase/phase-41-capture-terrain-validation-qr.md)).
    statut: StatutValidationTerrain
    valide_par_id: uuid.UUID | None
    valide_le: datetime | None
    commentaire_rejet: str | None


class ObservationLieuEcriture(BaseModel):
    categorie: CategorieObservationLieu
    constate_le: date
    texte: str = Field(min_length=1, max_length=1000)
    mission_id: uuid.UUID | None = None
    # Voir `ObservationClientEcriture.tache_id` ci-dessus.
    tache_id: uuid.UUID | None = None


class ObservationLieuLecture(ObservationLieuEcriture):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    lieu_id: uuid.UUID
    cree_par_id: uuid.UUID
    cree_le: datetime
    statut: StatutValidationTerrain
    valide_par_id: uuid.UUID | None
    valide_le: datetime | None
    commentaire_rejet: str | None


class JourneeEcriture(BaseModel):
    date: date


class JourneeLecture(JourneeEcriture):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    supprime_le: datetime | None
    cree_le: datetime
    modifie_le: datetime


class EmployeEcriture(BaseModel):
    nom: str = Field(min_length=1, max_length=120)
    # Sur `Employe`, pas `Utilisateur` (voir
    # [phase 31](../docs/phase/phase-31-aptitude-disponibilite-ressources.md)).
    telephone: str | None = Field(default=None, max_length=30)
    # Taux de coût estimé pour le calcul de marge, pas un système de paie (voir
    # [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md)) — donnée sensible, jamais
    # incluse dans `EmployeLecture` pour le rôle `employe` (voir `api/routers/employes.py`).
    taux_horaire_eur: float | None = Field(default=None, ge=0)


class EmployeLecture(EmployeEcriture):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    supprime_le: datetime | None
    cree_le: datetime
    modifie_le: datetime


class HabiliteEmployeEcriture(BaseModel):
    """Voir [phase 31](../docs/phase/phase-31-aptitude-disponibilite-ressources.md) — une
    entrée structurée et datée, jamais un champ texte libre, pour qu'une expiration soit
    détectable automatiquement."""

    libelle: str = Field(min_length=1, max_length=120)
    expire_le: date | None = None


class HabiliteEmployeLecture(HabiliteEmployeEcriture):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    employe_id: uuid.UUID
    cree_le: datetime


class IndisponibiliteEmployeEcriture(BaseModel):
    """Voir [phase 31](../docs/phase/phase-31-aptitude-disponibilite-ressources.md) — une
    période d'exception déclarée (congé, absence), jamais un calendrier de disponibilité
    positif complet."""

    debut_le: date
    fin_le: date
    motif: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def _verifier_periode_coherente(self) -> IndisponibiliteEmployeEcriture:
        if self.fin_le < self.debut_le:
            raise ValueError(
                "La date de fin doit être postérieure ou égale à la date de début."
            )
        return self


class IndisponibiliteEmployeLecture(IndisponibiliteEmployeEcriture):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    employe_id: uuid.UUID
    cree_le: datetime


class MissionEcriture(BaseModel):
    nom: str = Field(min_length=1, max_length=120)
    journee_id: uuid.UUID
    employe_ids: list[uuid.UUID] = Field(min_length=1)


class MissionLecture(MissionEcriture):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    statut: StatutMission
    supprime_le: datetime | None
    cree_le: datetime
    modifie_le: datetime
    # Calculé par le routeur (voir
    # [phase 20](../docs/phase/phase-20-prix-produits-boites-valorisation.md)), jamais persisté —
    # même précédent que `BlocLecture.valeur_totale_eur`.
    valeur_totale_eur: float = 0.0
    # Calculé par le routeur (voir
    # [phase 31](../docs/phase/phase-31-aptitude-disponibilite-ressources.md)) — un employé
    # affecté indisponible ou dont une habilitation a expiré à la date de la journée de la
    # mission, jamais persisté. Avertissement non bloquant, jamais un motif de rejet.
    avertissements_ressources: list[str] = Field(default_factory=list)
    # Marge dérivée (voir [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md)),
    # même précédent que `valeur_totale_eur` ci-dessus — `None` pour un compte `employe`
    # (garde-fou serveur explicite dans `api/routers/missions.py`).
    marge_totale_eur: float | None = None


class TrajetEcriture(BaseModel):
    mission_id: uuid.UUID
    nom: str = Field(min_length=1, max_length=120)
    # Saisie manuelle (voir [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md)) —
    # sert au coût variable du camion (`api/marge.py`).
    distance_km: float | None = Field(default=None, gt=0)


class TrajetLecture(TrajetEcriture):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    supprime_le: datetime | None
    cree_le: datetime
    modifie_le: datetime
    # Calculé par le routeur (voir
    # [phase 20](../docs/phase/phase-20-prix-produits-boites-valorisation.md)), jamais persisté —
    # même précédent que `BlocLecture.valeur_totale_eur`.
    valeur_totale_eur: float = 0.0
    # Marge dérivée (voir [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md)) —
    # `None` pour un compte `employe` (garde-fou serveur explicite dans
    # `api/routers/trajets.py`).
    marge_totale_eur: float | None = None


class FraisTrajetEcriture(BaseModel):
    """Voir [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md) — un frais divers
    daté et catégorisé, jamais un montant noyé dans un commentaire libre."""

    categorie: CategorieFraisTrajet
    montant_eur: float = Field(ge=0)
    constate_le: date


class FraisTrajetLecture(FraisTrajetEcriture):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    trajet_id: uuid.UUID
    cree_le: datetime


class ArretEcriture(BaseModel):
    trajet_id: uuid.UUID
    libelle: str = Field(min_length=1, max_length=120)
    rang: int = Field(ge=0)
    # Rattachement optionnel à un Lieu formel — voir `BlocEcriture.lieu_id`, même principe.
    lieu_id: uuid.UUID | None = None


class ArretLecture(ArretEcriture):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    supprime_le: datetime | None
    cree_le: datetime
    modifie_le: datetime


class TacheEcriture(BaseModel):
    trajet_id: uuid.UUID
    type_tache: TypeTache
    rang: int = Field(ge=0)
    camion_id: uuid.UUID
    arret_id: uuid.UUID | None = None
    bloc_ids: list[uuid.UUID] = Field(default_factory=list)
    # Voir [phase 29](../docs/phase/phase-29-historique-valeur-client.md) — `execute_par_id`
    # doit appartenir à la mission de la tâche (validé côté routeur, pas ici : nécessite un
    # accès DB). `debute_le`/`termine_le` sont renseignés par l'app terrain au moment réel de
    # l'exécution, pas à la création de la tâche.
    execute_par_id: uuid.UUID | None = None
    debute_le: datetime | None = None
    termine_le: datetime | None = None

    @model_validator(mode="after")
    def _verifier_arret_coherent_avec_type(self) -> TacheEcriture:
        """Un arrêt est requis pour un dépôt/une récupération, absent pour un
        chargement/déchargement (fait au dépôt) — dupliqué en base par
        `ck_tache_arret_coherent_avec_type` (défense en profondeur).
        """
        depot_ou_recuperation = self.type_tache in (TypeTache.DEPOT, TypeTache.RECUPERATION)
        if depot_ou_recuperation and self.arret_id is None:
            raise ValueError("Un arrêt est requis pour une tâche de dépôt ou récupération.")
        if not depot_ou_recuperation and self.arret_id is not None:
            raise ValueError("Une tâche de chargement/déchargement n'a pas d'arrêt.")
        return self


class TacheLecture(TacheEcriture):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    supprime_le: datetime | None
    cree_le: datetime
    modifie_le: datetime
    # Calculé par le routeur à la création/modification d'une tâche de dépôt (voir
    # [phase 18](../docs/phase/phase-18-disponibilite-stock-produit.md)), jamais persisté ni
    # recalculé à la lecture (`GET`) — `[]` par défaut, y compris pour les autres types de
    # tâche. Avertissement non bloquant, jamais un motif de rejet.
    avertissements_stock: list[str] = Field(default_factory=list)
    # Calculé par le routeur (voir
    # [phase 31](../docs/phase/phase-31-aptitude-disponibilite-ressources.md)) — camion
    # en maintenance/hors service, ou `execute_par_id` indisponible/habilitation expirée à la
    # date de la journée de cette tâche, jamais persisté. Avertissement non bloquant.
    avertissements_ressources: list[str] = Field(default_factory=list)
    # Coûts figés au moment où `debute_le` est renseigné pour la première fois (voir
    # [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md)), jamais fournis par le
    # client. Invisibles au rôle `employe` (`cout_horaire_execution_eur` dérive du taux horaire
    # de l'employé, une donnée sensible) — garde-fou serveur explicite dans
    # `api/routers/taches.py`.
    cout_horaire_execution_eur: float | None = None
    cout_camion_par_km_eur: float | None = None
    cout_camion_fixe_journalier_eur: float | None = None


class PlanificationMissionDemande(BaseModel):
    """Voir [phase 13](../docs/phase/phase-13-planification-automatique.md) —
    `POST /missions/{id}/planifier` : génère automatiquement trajet/arrêts/tâches à partir
    d'une sélection de blocs, d'un pool de camions candidats et d'arrêts ordonnés.
    """

    bloc_ids: list[uuid.UUID] = Field(min_length=1)
    camion_ids_disponibles: list[uuid.UUID] = Field(min_length=1)
    arrets: list[str] = Field(min_length=1)


class CalculDemande(BaseModel):
    mission_id: uuid.UUID | None = None
    camion_ids: list[uuid.UUID] | None = Field(default=None, min_length=1)
    bloc_ids: list[uuid.UUID] | None = Field(default=None, min_length=1)
    ordre_destinations: list[str] | None = None
    marge_cm: float | None = Field(default=None, ge=0)
    marge_volume_ratio: float | None = Field(default=None, gt=0, le=1)

    @model_validator(mode="after")
    def _verifier_mission_ou_listes_explicites(self) -> CalculDemande:
        """Le calcul se lance soit depuis une mission (flotte/blocs/ordre dérivés, voir
        [phase 6](../docs/phase/phase-6-missions-trajets.md)), soit en mode ad hoc — jamais
        sans aucune des deux sources.
        """
        if self.mission_id is None and (self.camion_ids is None or self.bloc_ids is None):
            raise ValueError("Fournir soit mission_id, soit camion_ids et bloc_ids.")
        return self


class CalculLecture(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    statut: StatutCalcul
    mission_id: uuid.UUID | None
    camion_ids: list[str]
    bloc_ids: list[str]
    marge_cm: float
    marge_volume_ratio: float
    resultat: dict[str, object]
    cree_le: datetime


class StatistiqueJournee(BaseModel):
    """Voir [phase 21](../docs/phase/phase-21-statistiques-comptables.md)."""

    date: date
    nb_missions: int
    valeur_totale_eur: float
    poids_total_kg: float


class StatistiqueCamion(BaseModel):
    """Voir [phase 21](../docs/phase/phase-21-statistiques-comptables.md) — taux de remplissage
    moyen (0.0-1.0, peut dépasser 1.0 en cas de surcharge) sur les étapes de rejeu des calculs de
    l'intervalle."""

    camion_id: uuid.UUID
    camion_nom: str
    nb_etapes: int
    taux_remplissage_poids_moyen: float
    taux_remplissage_volume_moyen: float


class StatistiquesComptables(BaseModel):
    par_journee: list[StatistiqueJournee]
    par_camion: list[StatistiqueCamion]


class PieceJointeLecture(BaseModel):
    """Métadonnées seules — le contenu binaire se lit via
    `GET /pieces-jointes/{id}/contenu`, jamais embarqué dans ce schéma (voir
    [phase 33](../docs/phase/phase-33-pieces-jointes-generiques.md))."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    type_entite: TypeEntitePieceJointe
    entite_id: uuid.UUID
    nom_fichier: str
    type_mime: str
    taille_octets: int
    cree_par_id: uuid.UUID
    cree_le: datetime


class IncidentOperationnelEcriture(BaseModel):
    """Un constat daté et catégorisé côté exécution — symétrique du journal d'observations
    Client/Lieu de la [phase 28](../docs/phase/phase-28-clients-contraintes-trajet.md), voir
    [phase 34](../docs/phase/phase-34-journal-incidents-operationnels.md). Rattaché à
    exactement une des cinq entités ci-dessous — jamais un incident orphelin ou ambigu."""

    categorie: CategorieIncidentOperationnel
    constate_le: datetime
    texte: str = Field(min_length=1, max_length=1000)
    cout_estime_eur: float | None = Field(default=None, ge=0)
    mission_id: uuid.UUID | None = None
    trajet_id: uuid.UUID | None = None
    tache_id: uuid.UUID | None = None
    camion_id: uuid.UUID | None = None
    bloc_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def _verifier_rattachement_unique(self) -> IncidentOperationnelEcriture:
        rattachements = (
            self.mission_id,
            self.trajet_id,
            self.tache_id,
            self.camion_id,
            self.bloc_id,
        )
        if sum(rattachement is not None for rattachement in rattachements) != 1:
            raise ValueError(
                "Un incident doit être rattaché à exactement une entité (mission, trajet, "
                "tâche, camion ou bloc)."
            )
        return self


class IncidentOperationnelLecture(IncidentOperationnelEcriture):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    supprime_le: datetime | None
    cree_par_id: uuid.UUID
    cree_le: datetime
    # Workflow brouillon → validé/rejeté (voir
    # [phase 41](../docs/phase/phase-41-capture-terrain-validation-qr.md)) — axe orthogonal à
    # `supprime_le` ci-dessus (corbeille), jamais fusionné.
    statut: StatutValidationTerrain
    valide_par_id: uuid.UUID | None
    valide_le: datetime | None
    commentaire_rejet: str | None


class LigneDeclarationPerte(BaseModel):
    """Une ligne de perte déclarée : `quantite_perdue` unités de `produit_id` (voir
    [phase 40](../docs/phase/phase-40-declaration-perte-produit.md))."""

    produit_id: uuid.UUID
    quantite_perdue: int = Field(gt=0)


class LigneDeclarationPerteLecture(LigneDeclarationPerte):
    """Porte en plus le prix d'achat figé au moment de la validation (voir
    `api/routers/declarations_perte.py`) — `None` tant que la déclaration n'est pas `VALIDEE`,
    jamais fourni par le client."""

    prix_achat_unitaire_eur_au_moment: float | None = Field(default=None, ge=0)


class DeclarationPerteEcriture(BaseModel):
    """Voir [phase 40](../docs/phase/phase-40-declaration-perte-produit.md) — rattachée à une
    tâche de dépôt/récupération, jamais à un bloc ni un arrêt directement."""

    tache_id: uuid.UUID
    lignes: Sequence[LigneDeclarationPerte] = Field(min_length=1)


class DeclarationPerteLecture(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    entreprise_id: uuid.UUID
    tache_id: uuid.UUID
    lignes: Sequence[LigneDeclarationPerteLecture]
    statut: StatutValidationTerrain
    declare_par_id: uuid.UUID
    declare_le: datetime
    valide_par_id: uuid.UUID | None
    valide_le: datetime | None
    commentaire_rejet: str | None
    cout_total_eur: float | None


class DeclarationPerteRejetEcriture(BaseModel):
    commentaire_rejet: str | None = Field(default=None, max_length=1000)


class TrajetAValiderLecture(BaseModel):
    """Agrège les captures terrain `DECLAREE` rattachées à un trajet — les quatre entités du
    workflow brouillon/validé/rejeté confondues (voir
    [phase 41](../docs/phase/phase-41-capture-terrain-validation-qr.md)) : c'est l'écran ouvert
    par le scan du QR pointeur affiché sur le mobile de l'employé à la clôture du trajet.
    `GET /trajets/{id}/a-valider` (`api/routers/trajets.py`)."""

    model_config = ConfigDict(from_attributes=True)

    observations_client: Sequence[ObservationClientLecture]
    observations_lieu: Sequence[ObservationLieuLecture]
    incidents: Sequence[IncidentOperationnelLecture]
    declarations_perte: Sequence[DeclarationPerteLecture]
