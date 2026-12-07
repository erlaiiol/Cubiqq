"""Endpoints CRUD pour les clients (voir
[phase 28](../docs/phase/phase-28-clients-contraintes-trajet.md)) — la personne/l'entreprise
avec qui on est en relation, distincte du [Lieu][api.routers.lieux] physique où on
livre/récupère (voir `api/routers/lieux.py`).
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.corbeille import DELAI_RESTAURATION
from api.database import get_db
from api.historique_client import historique_client
from api.models import (
    ClientORM,
    ObservationClientORM,
    RoleUtilisateur,
    StatutValidationTerrain,
    Tache,
    Utilisateur,
)
from api.routers.employes import get_employes_actifs_ou_404
from api.routers.missions import get_mission_ou_404
from api.schemas import (
    ClientEcriture,
    ClientLecture,
    ClientStatutRelationEcriture,
    EmployeRencontreLecture,
    HistoriqueClientLecture,
    ObservationClientEcriture,
    ObservationClientLecture,
    RejetEcriture,
)
from api.security import exiger_role, obtenir_utilisateur_courant
from api.tenant import entreprise_id_courante

router = APIRouter(prefix="/clients", tags=["clients"])

_peut_ecrire = exiger_role(RoleUtilisateur.RESPONSABLE_LOGISTIQUE)
# Capture terrain (voir [phase 41](../../docs/phase/phase-41-capture-terrain-validation-qr.md)) —
# ouverture ciblée au rôle `EMPLOYE`, seulement pour la création d'une observation, jamais pour
# le CRUD Client lui-même (`_peut_ecrire` ci-dessus, inchangé).
_peut_creer_capture = exiger_role(RoleUtilisateur.EMPLOYE, RoleUtilisateur.RESPONSABLE_LOGISTIQUE)


def get_client_ou_404(db: Session, entreprise_id: uuid.UUID, client_id: uuid.UUID) -> ClientORM:
    """Réutilisé par `api/routers/lieux.py` pour valider `LieuEcriture.client_id`."""
    client = db.scalar(
        select(ClientORM).where(
            ClientORM.id == client_id, ClientORM.entreprise_id == entreprise_id
        )
    )
    if client is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Client introuvable.")
    return client


@router.post("", response_model=ClientLecture, status_code=status.HTTP_201_CREATED)
def creer_client(
    donnees: ClientEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> ClientORM:
    client = ClientORM(**donnees.model_dump(), entreprise_id=entreprise_id)
    db.add(client)
    db.commit()
    db.refresh(client)
    return client


@router.get("", response_model=list[ClientLecture])
def lister_clients(
    corbeille: bool = False,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> list[ClientORM]:
    condition = (
        ClientORM.supprime_le.is_not(None) if corbeille else ClientORM.supprime_le.is_(None)
    )
    return list(
        db.scalars(
            select(ClientORM)
            .where(ClientORM.entreprise_id == entreprise_id, condition)
            .order_by(ClientORM.nom)
        )
    )


@router.get("/{client_id}", response_model=ClientLecture)
def lire_client(
    client_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> ClientORM:
    return get_client_ou_404(db, entreprise_id, client_id)


@router.put("/{client_id}", response_model=ClientLecture)
def modifier_client(
    client_id: uuid.UUID,
    donnees: ClientEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> ClientORM:
    client = get_client_ou_404(db, entreprise_id, client_id)
    for champ, valeur in donnees.model_dump().items():
        setattr(client, champ, valeur)
    db.commit()
    db.refresh(client)
    return client


@router.delete("/{client_id}", response_model=ClientLecture)
def mettre_a_la_corbeille(
    client_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> ClientORM:
    client = get_client_ou_404(db, entreprise_id, client_id)
    if client.supprime_le is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Ce client est dans la corbeille."
        )
    client.supprime_le = datetime.now(UTC)
    db.commit()
    db.refresh(client)
    return client


@router.post("/{client_id}/restaurer", response_model=ClientLecture)
def restaurer_client(
    client_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> ClientORM:
    client = get_client_ou_404(db, entreprise_id, client_id)
    if client.supprime_le is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Introuvable dans la corbeille."
        )
    if datetime.now(UTC) - client.supprime_le > DELAI_RESTAURATION:
        raise HTTPException(
            status_code=status.HTTP_410_GONE, detail="Délai de restauration dépassé."
        )
    client.supprime_le = None
    db.commit()
    db.refresh(client)
    return client


def _get_tache_ou_404(db: Session, entreprise_id: uuid.UUID, tache_id: uuid.UUID) -> Tache:
    """Une tâche active de l'entreprise courante, sans restriction de type — contrairement à
    `declarations_perte.py::_get_tache_declarable_ou_erreur`, une observation n'est pas liée à
    la composition/au stock d'un dépôt/une récupération (voir décision du point de granularité
    de la [phase 41](../../docs/phase/phase-41-capture-terrain-validation-qr.md))."""
    tache = db.scalar(
        select(Tache).where(
            Tache.id == tache_id,
            Tache.entreprise_id == entreprise_id,
            Tache.supprime_le.is_(None),
        )
    )
    if tache is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tâche introuvable.")
    return tache


def _get_observation_client_ou_404(
    db: Session, entreprise_id: uuid.UUID, client_id: uuid.UUID, observation_id: uuid.UUID
) -> ObservationClientORM:
    observation = db.scalar(
        select(ObservationClientORM).where(
            ObservationClientORM.id == observation_id,
            ObservationClientORM.entreprise_id == entreprise_id,
            ObservationClientORM.client_id == client_id,
        )
    )
    if observation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Observation introuvable."
        )
    return observation


@router.post(
    "/{client_id}/observations",
    response_model=ObservationClientLecture,
    status_code=status.HTTP_201_CREATED,
)
def creer_observation_client(
    client_id: uuid.UUID,
    donnees: ObservationClientEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(_peut_creer_capture),
) -> ObservationClientORM:
    """Voir [phase 41](../../docs/phase/phase-41-capture-terrain-validation-qr.md), décision 5 —
    une saisie manager directe est créée `VALIDEE` d'emblée, seule une saisie `EMPLOYE` transite
    par `DECLAREE`."""
    get_client_ou_404(db, entreprise_id, client_id)
    if donnees.mission_id is not None:
        get_mission_ou_404(db, entreprise_id, donnees.mission_id)
    if donnees.employe_id is not None:
        get_employes_actifs_ou_404(db, entreprise_id, [donnees.employe_id])
    if donnees.tache_id is not None:
        _get_tache_ou_404(db, entreprise_id, donnees.tache_id)
    statut = (
        StatutValidationTerrain.DECLAREE
        if utilisateur.role == RoleUtilisateur.EMPLOYE
        else StatutValidationTerrain.VALIDEE
    )
    observation = ObservationClientORM(
        **donnees.model_dump(),
        client_id=client_id,
        entreprise_id=entreprise_id,
        cree_par_id=utilisateur.id,
        statut=statut,
    )
    db.add(observation)
    db.commit()
    db.refresh(observation)
    return observation


@router.get("/{client_id}/observations", response_model=list[ObservationClientLecture])
def lister_observations_client(
    client_id: uuid.UUID,
    statut: StatutValidationTerrain | None = None,
    trajet_id: uuid.UUID | None = None,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> list[ObservationClientORM]:
    get_client_ou_404(db, entreprise_id, client_id)
    conditions = [
        ObservationClientORM.client_id == client_id,
        ObservationClientORM.entreprise_id == entreprise_id,
    ]
    if statut is not None:
        conditions.append(ObservationClientORM.statut == statut)
    if trajet_id is not None:
        tache_ids = select(Tache.id).where(Tache.trajet_id == trajet_id)
        conditions.append(ObservationClientORM.tache_id.in_(tache_ids))
    return list(
        db.scalars(
            select(ObservationClientORM)
            .where(*conditions)
            .order_by(ObservationClientORM.constate_le.desc())
        )
    )


@router.post(
    "/{client_id}/observations/{observation_id}/valider",
    response_model=ObservationClientLecture,
)
def valider_observation_client(
    client_id: uuid.UUID,
    observation_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(_peut_ecrire),
) -> ObservationClientORM:
    observation = _get_observation_client_ou_404(db, entreprise_id, client_id, observation_id)
    if observation.statut != StatutValidationTerrain.DECLAREE:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Seule une observation en attente peut être validée.",
        )
    observation.statut = StatutValidationTerrain.VALIDEE
    observation.valide_par_id = utilisateur.id
    observation.valide_le = datetime.now(UTC)
    db.commit()
    db.refresh(observation)
    return observation


@router.post(
    "/{client_id}/observations/{observation_id}/rejeter",
    response_model=ObservationClientLecture,
)
def rejeter_observation_client(
    client_id: uuid.UUID,
    observation_id: uuid.UUID,
    donnees: RejetEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(_peut_ecrire),
) -> ObservationClientORM:
    observation = _get_observation_client_ou_404(db, entreprise_id, client_id, observation_id)
    if observation.statut != StatutValidationTerrain.DECLAREE:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Seule une observation en attente peut être rejetée.",
        )
    observation.statut = StatutValidationTerrain.REJETEE
    observation.valide_par_id = utilisateur.id
    observation.valide_le = datetime.now(UTC)
    observation.commentaire_rejet = donnees.commentaire_rejet
    db.commit()
    db.refresh(observation)
    return observation


@router.get("/{client_id}/historique", response_model=HistoriqueClientLecture)
def lire_historique_client(
    client_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(obtenir_utilisateur_courant),
) -> HistoriqueClientLecture:
    """Voir [phase 29](../docs/phase/phase-29-historique-valeur-client.md) — valeur totale
    livrée, fréquence, tendance récente et employés rencontrés, entièrement dérivés
    (`api/historique_client.py`). `marge_totale_eur` (voir
    [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md)) est `None` pour un compte
    `employe` — garde-fou serveur explicite, pas seulement une omission côté UI."""
    get_client_ou_404(db, entreprise_id, client_id)
    resultat = historique_client(db, entreprise_id, client_id)
    return HistoriqueClientLecture(
        valeur_totale_eur=resultat.valeur_totale_eur,
        nb_livraisons=resultat.nb_livraisons,
        valeur_six_derniers_mois_eur=resultat.valeur_six_derniers_mois_eur,
        valeur_six_mois_precedents_eur=resultat.valeur_six_mois_precedents_eur,
        employes_rencontres=[
            EmployeRencontreLecture(
                employe_id=e.employe_id, employe_nom=e.employe_nom, nb_taches=e.nb_taches
            )
            for e in resultat.employes_rencontres
        ],
        marge_totale_eur=(
            resultat.marge_totale_eur
            if utilisateur.role != RoleUtilisateur.EMPLOYE
            else None
        ),
    )


@router.patch("/{client_id}/statut-relation", response_model=ClientLecture)
def ajuster_statut_relation(
    client_id: uuid.UUID,
    donnees: ClientStatutRelationEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> ClientORM:
    """Ajustable indépendamment du reste de la fiche client (voir
    [phase 29](../docs/phase/phase-29-historique-valeur-client.md)) — jamais via le `PUT`
    complet (`ClientEcriture` ne porte pas `statut_relation`, précisément pour que ce champ ne
    soit jamais écrasé silencieusement par une modification des autres champs)."""
    client = get_client_ou_404(db, entreprise_id, client_id)
    client.statut_relation = donnees.statut_relation
    db.commit()
    db.refresh(client)
    return client
