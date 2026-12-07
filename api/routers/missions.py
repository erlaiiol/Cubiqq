"""Endpoints CRUD pour les missions (voir
[phase 6](../docs/phase/phase-6-missions-trajets.md)) — un ou plusieurs employés affectés à un
ou plusieurs trajets, rattachés à une journée. Pas de flotte de camions ici : les camions se
rattachent aux tâches individuelles (voir `api/routers/taches.py`), pas à la mission globale.

Le contenu (trajets/arrêts/tâches) reste librement modifiable quel que soit le statut de la
mission — un employé doit pouvoir corriger le contenu en cours de route (ex. bloc cassé à
remplacer). Seules les transitions de statut elles-mêmes (`demarrer`/`cloturer`) suivent une
machine à états stricte, sans aucun effet de bord sur `Bloc` (réservé à la
[phase 7](../docs/phase/phase-7-cycle-vie-blocs.md)).
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from api.composition import lignes_depuis_composition
from api.corbeille import DELAI_RESTAURATION, marquer_cascade_mission
from api.database import get_db
from api.marge import marge_mission
from api.mission_taches import blocs_par_type_tache_de_la_mission
from api.models import (
    BlocORM,
    CalculORM,
    Mission,
    ProduitORM,
    RoleUtilisateur,
    StatutBloc,
    StatutMission,
    TypeTache,
    Utilisateur,
)
from api.ressources import avertissements_affectation_mission
from api.routers.employes import get_employes_actifs_ou_404
from api.routers.journees import get_journee_active_ou_404
from api.schemas import CalculLecture, MissionEcriture, MissionLecture, PlanificationMissionDemande
from api.security import exiger_role, obtenir_utilisateur_courant
from api.tenant import entreprise_id_courante
from api.valorisation import valeur_mission

router = APIRouter(prefix="/missions", tags=["missions"])

_peut_ecrire = exiger_role(RoleUtilisateur.RESPONSABLE_LOGISTIQUE)


def get_mission_ou_404(db: Session, entreprise_id: uuid.UUID, mission_id: uuid.UUID) -> Mission:
    """Réutilisé par `api/routers/clients.py`/`lieux.py` pour valider `mission_id` sur une
    observation — sans exiger que la mission soit active, contrairement à
    `get_mission_active_ou_404` ci-dessous (une observation peut légitimement référencer une
    mission depuis archivée/mise à la corbeille)."""
    mission = db.scalar(
        select(Mission).where(Mission.id == mission_id, Mission.entreprise_id == entreprise_id)
    )
    if mission is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mission introuvable.")
    return mission


def _lecture_avec_valeur(db: Session, mission: Mission, utilisateur: Utilisateur) -> MissionLecture:
    """`valeur_totale_eur` (voir
    [phase 20](../docs/phase/phase-20-prix-produits-boites-valorisation.md)) dépend d'une
    traversée trajets→tâches→blocs, même précédent que
    `api/routers/blocs.py::_lecture_avec_valeur`/`api/routers/taches.py::_lecture_avec_avertissements`.
    `avertissements_ressources` (voir
    [phase 31](../docs/phase/phase-31-aptitude-disponibilite-ressources.md)) dépend d'une
    requête DB supplémentaire par employé affecté, même principe. `marge_totale_eur` (voir
    [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md)) est `None` pour un compte
    `employe` — garde-fou serveur explicite."""
    entreprise_id = mission.entreprise_id
    return MissionLecture.model_validate(mission).model_copy(
        update={
            "valeur_totale_eur": valeur_mission(db, mission.id),
            "avertissements_ressources": avertissements_affectation_mission(
                db, entreprise_id, mission
            ),
            "marge_totale_eur": (
                marge_mission(db, mission.id)
                if utilisateur.role != RoleUtilisateur.EMPLOYE
                else None
            ),
        }
    )


def get_mission_active_ou_404(
    db: Session, entreprise_id: uuid.UUID, mission_id: uuid.UUID
) -> Mission:
    """Réutilisé par `api/routers/trajets.py` et `api/routers/calculs.py`."""
    mission = get_mission_ou_404(db, entreprise_id, mission_id)
    if mission.supprime_le is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Cette mission est dans la corbeille."
        )
    return mission


def _appliquer_donnees(
    db: Session, entreprise_id: uuid.UUID, mission: Mission, donnees: MissionEcriture
) -> None:
    get_journee_active_ou_404(db, entreprise_id, donnees.journee_id)
    employes = get_employes_actifs_ou_404(db, entreprise_id, donnees.employe_ids)
    mission.nom = donnees.nom
    mission.journee_id = donnees.journee_id
    mission.employes = employes


@router.post("", response_model=MissionLecture, status_code=status.HTTP_201_CREATED)
def creer_mission(
    donnees: MissionEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(_peut_ecrire),
) -> MissionLecture:
    mission = Mission(statut=StatutMission.PLANIFIEE, entreprise_id=entreprise_id)
    _appliquer_donnees(db, entreprise_id, mission, donnees)
    db.add(mission)
    db.commit()
    db.refresh(mission)
    return _lecture_avec_valeur(db, mission, utilisateur)


@router.get("", response_model=list[MissionLecture])
def lister_missions(
    corbeille: bool = False,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(obtenir_utilisateur_courant),
) -> list[MissionLecture]:
    condition = Mission.supprime_le.is_not(None) if corbeille else Mission.supprime_le.is_(None)
    missions = db.scalars(
        select(Mission)
        .where(Mission.entreprise_id == entreprise_id, condition)
        .order_by(Mission.cree_le)
    )
    return [_lecture_avec_valeur(db, mission, utilisateur) for mission in missions]


@router.get("/{mission_id}", response_model=MissionLecture)
def lire_mission(
    mission_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(obtenir_utilisateur_courant),
) -> MissionLecture:
    return _lecture_avec_valeur(
        db, get_mission_ou_404(db, entreprise_id, mission_id), utilisateur
    )


@router.put("/{mission_id}", response_model=MissionLecture)
def modifier_mission(
    mission_id: uuid.UUID,
    donnees: MissionEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(_peut_ecrire),
) -> MissionLecture:
    mission = get_mission_ou_404(db, entreprise_id, mission_id)
    _appliquer_donnees(db, entreprise_id, mission, donnees)
    db.commit()
    db.refresh(mission)
    return _lecture_avec_valeur(db, mission, utilisateur)


@router.delete("/{mission_id}", response_model=MissionLecture)
def mettre_a_la_corbeille(
    mission_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(_peut_ecrire),
) -> MissionLecture:
    mission = get_mission_active_ou_404(db, entreprise_id, mission_id)
    quand = datetime.now(UTC)
    mission.supprime_le = quand
    marquer_cascade_mission(db, mission_id, None, quand)
    db.commit()
    db.refresh(mission)
    return _lecture_avec_valeur(db, mission, utilisateur)


@router.post("/{mission_id}/restaurer", response_model=MissionLecture)
def restaurer_mission(
    mission_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(_peut_ecrire),
) -> MissionLecture:
    mission = get_mission_ou_404(db, entreprise_id, mission_id)
    if mission.supprime_le is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Introuvable dans la corbeille."
        )
    if datetime.now(UTC) - mission.supprime_le > DELAI_RESTAURATION:
        raise HTTPException(
            status_code=status.HTTP_410_GONE, detail="Délai de restauration dépassé."
        )
    ancien = mission.supprime_le
    mission.supprime_le = None
    marquer_cascade_mission(db, mission_id, ancien, None)
    db.commit()
    db.refresh(mission)
    return _lecture_avec_valeur(db, mission, utilisateur)


@router.post("/{mission_id}/demarrer", response_model=MissionLecture)
def demarrer_mission(
    mission_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(_peut_ecrire),
) -> MissionLecture:
    """Fait aussi passer les blocs référencés par les tâches de la mission en `en_mission`
    (voir [phase 7](../docs/phase/phase-7-cycle-vie-blocs.md)) — seul le démarrage/la clôture
    pilotent le statut d'un bloc, jamais une action bloc par bloc.
    """
    mission = get_mission_active_ou_404(db, entreprise_id, mission_id)
    if mission.statut != StatutMission.PLANIFIEE:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="La mission doit être planifiée pour démarrer.",
        )
    mission.statut = StatutMission.EN_COURS
    blocs_ids = set(blocs_par_type_tache_de_la_mission(db, mission_id).keys())
    if blocs_ids:
        db.execute(
            update(BlocORM).where(BlocORM.id.in_(blocs_ids)).values(statut=StatutBloc.EN_MISSION)
        )
    db.commit()
    db.refresh(mission)
    return _lecture_avec_valeur(db, mission, utilisateur)


def _ajuster_stock_produits(
    db: Session, blocs_deposes: list[BlocORM], blocs_rentres: list[BlocORM]
) -> None:
    """Ajuste `Produit.stock_total` à la clôture d'une mission (voir
    [phase 18](../docs/phase/phase-18-disponibilite-stock-produit.md)) : un bloc déposé livre
    son contenu chez le client (sort du stock), un bloc rentré ramène le sien (revient au
    stock). Jamais négatif : un stock mal tenu par ailleurs ne doit jamais faire échouer une
    clôture de mission (cohérent avec la philosophie "jamais bloquant" du reste de l'app).
    """
    deltas: dict[uuid.UUID, int] = {}
    for bloc in blocs_deposes:
        for ligne in lignes_depuis_composition(bloc.composition):
            produit_id = uuid.UUID(ligne.produit_id)
            deltas[produit_id] = deltas.get(produit_id, 0) - ligne.quantite
    for bloc in blocs_rentres:
        for ligne in lignes_depuis_composition(bloc.composition):
            produit_id = uuid.UUID(ligne.produit_id)
            deltas[produit_id] = deltas.get(produit_id, 0) + ligne.quantite

    for produit_id, delta in deltas.items():
        produit = db.get(ProduitORM, produit_id)
        if produit is None:
            continue
        produit.stock_total = max(0, produit.stock_total + delta)


@router.post("/{mission_id}/cloturer", response_model=MissionLecture)
def cloturer_mission(
    mission_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(_peut_ecrire),
) -> MissionLecture:
    """Répartit aussi les blocs référencés par les tâches de la mission (voir
    [phase 7](../docs/phase/phase-7-cycle-vie-blocs.md)) : `depose` (état terminal) pour un
    bloc référencé par au moins une tâche de dépôt, `a_la_maison` sinon
    (chargement/récupération seulement). Ajuste également le stock des produits composant ces
    blocs (voir [phase 18](../docs/phase/phase-18-disponibilite-stock-produit.md)).
    """
    mission = get_mission_active_ou_404(db, entreprise_id, mission_id)
    if mission.statut != StatutMission.EN_COURS:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="La mission doit être en cours pour être clôturée.",
        )
    mission.statut = StatutMission.TERMINEE
    par_type = blocs_par_type_tache_de_la_mission(db, mission_id)
    deposes = {bloc_id for bloc_id, types in par_type.items() if TypeTache.DEPOT in types}
    rentres = set(par_type.keys()) - deposes
    if deposes:
        db.execute(update(BlocORM).where(BlocORM.id.in_(deposes)).values(statut=StatutBloc.DEPOSE))
    if rentres:
        db.execute(
            update(BlocORM).where(BlocORM.id.in_(rentres)).values(statut=StatutBloc.A_LA_MAISON)
        )
    blocs_deposes = list(db.scalars(select(BlocORM).where(BlocORM.id.in_(deposes))))
    blocs_rentres = list(db.scalars(select(BlocORM).where(BlocORM.id.in_(rentres))))
    _ajuster_stock_produits(db, blocs_deposes, blocs_rentres)
    db.commit()
    db.refresh(mission)
    return _lecture_avec_valeur(db, mission, utilisateur)


@router.post(
    "/{mission_id}/planifier",
    response_model=CalculLecture,
    status_code=status.HTTP_201_CREATED,
)
def planifier_mission(
    mission_id: uuid.UUID,
    donnees: PlanificationMissionDemande,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(_peut_ecrire),
) -> CalculORM:
    """Voir [phase 13](../docs/phase/phase-13-planification-automatique.md) — génère
    automatiquement trajet/arrêts/tâches. Import différé pour éviter un cycle d'imports :
    `api/planification_mission.py` réutilise `get_mission_active_ou_404` défini ci-dessus.
    """
    from api.planification_mission import planifier_mission_automatiquement

    return planifier_mission_automatiquement(
        db,
        entreprise_id,
        mission_id,
        donnees.bloc_ids,
        donnees.camion_ids_disponibles,
        donnees.arrets,
        utilisateur,
    )
