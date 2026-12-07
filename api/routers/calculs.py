from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.database import get_db
from api.engine_adapters import (
    camion_orm_vers_domaine,
    construire_resultat_calcul,
    plan_depuis_resultat_stocke,
)
from api.mission_taches import (
    EtapeChargement,
    etapes_de_la_mission,
    sequence_retrait_de_la_mission,
    taches_actives_de_la_mission,
)
from api.models import BlocORM, CalculORM, CamionORM, RoleUtilisateur, Utilisateur
from api.routers.camions import get_camion_ou_404
from api.routers.missions import get_mission_active_ou_404
from api.schemas import CalculDemande, CalculLecture
from api.security import exiger_role
from api.tenant import entreprise_id_courante
from engine.placement import PlanPlacement
from engine.rendering import rendu_vue_arriere, rendu_vue_dessus
from engine.validation import MARGE_SECURITE_CM_DEFAUT, MARGE_SECURITE_VOLUME_RATIO_DEFAUT

router = APIRouter(prefix="/calculs", tags=["calculs"])

_peut_lancer = exiger_role(RoleUtilisateur.RESPONSABLE_LOGISTIQUE)


def _recuperer_camions_ou_404(
    db: Session, entreprise_id: uuid.UUID, ids: list[uuid.UUID]
) -> list[CamionORM]:
    lignes = list(
        db.scalars(
            select(CamionORM).where(
                CamionORM.id.in_(ids), CamionORM.entreprise_id == entreprise_id
            )
        )
    )
    trouves = {ligne.id for ligne in lignes}
    manquants = [str(i) for i in ids if i not in trouves]
    if manquants:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Camion(s) introuvable(s) : {', '.join(manquants)}.",
        )
    return lignes


def _recuperer_blocs_ou_404(
    db: Session, entreprise_id: uuid.UUID, ids: list[uuid.UUID]
) -> list[BlocORM]:
    lignes = list(
        db.scalars(
            select(BlocORM).where(BlocORM.id.in_(ids), BlocORM.entreprise_id == entreprise_id)
        )
    )
    trouves = {ligne.id for ligne in lignes}
    manquants = [str(i) for i in ids if i not in trouves]
    if manquants:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Bloc(s) introuvable(s) : {', '.join(manquants)}.",
        )
    a_la_corbeille = [str(ligne.id) for ligne in lignes if ligne.supprime_le is not None]
    if a_la_corbeille:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Bloc(s) à la corbeille : {', '.join(a_la_corbeille)}.",
        )
    return lignes


def _deriver_depuis_mission(
    db: Session, entreprise_id: uuid.UUID, mission_id: uuid.UUID
) -> tuple[list[CamionORM], list[BlocORM], list[EtapeChargement]]:
    """Dérive flotte/blocs/étapes de rejeu à partir des tâches d'une mission (voir
    [phase 6](../docs/phase/phase-6-missions-trajets.md) pour la flotte/les blocs,
    [phase 11](../docs/phase/phase-11-rejeu-trajet.md) pour les étapes). Simplification v1
    toujours d'actualité (voir [phase 9](../docs/phase/phase-9-optimisations-avancees.md)) :
    une seule séquence de retrait plate, appliquée uniformément à tous les camions du calcul
    par `placer_blocs` — une mission à plusieurs trajets/camions distincts n'a pas encore une
    séquence différenciée par camion.
    """
    get_mission_active_ou_404(db, entreprise_id, mission_id)
    camion_ids: set[uuid.UUID] = set()
    bloc_ids: set[uuid.UUID] = set()
    for tache in taches_actives_de_la_mission(db, mission_id):
        camion_ids.add(tache.camion_id)
        bloc_ids.update(bloc.id for bloc in tache.blocs if bloc.supprime_le is None)

    # Filtre `entreprise_id` redondant en pratique (une tâche d'une mission déjà validée
    # ci-dessus ne peut référencer qu'un camion/bloc du même tenant, ces derniers étant
    # eux-mêmes validés à l'écriture par `api/routers/taches.py::_appliquer_donnees`) — mais
    # explicite quand même (voir development-rules.md, "ne jamais faire confiance à la seule
    # FOREIGN KEY") plutôt que de compter implicitement sur cette garantie transitive, même
    # précédent que `api/routers/blocs.py::_verifier_references_ou_404`.
    camions = list(
        db.scalars(
            select(CamionORM).where(
                CamionORM.id.in_(camion_ids), CamionORM.entreprise_id == entreprise_id
            )
        )
    )
    blocs = list(
        db.scalars(
            select(BlocORM).where(
                BlocORM.id.in_(bloc_ids),
                BlocORM.entreprise_id == entreprise_id,
                BlocORM.supprime_le.is_(None),
            )
        )
    )
    if not blocs:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Aucun bloc rattaché à cette mission.",
        )
    etapes = etapes_de_la_mission(db, mission_id)
    return camions, blocs, etapes


@router.post("", response_model=CalculLecture, status_code=status.HTTP_201_CREATED)
def lancer_calcul(
    demande: CalculDemande,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(_peut_lancer),
) -> CalculORM:
    ordre_destinations: list[str] | None = None
    sequence_retrait: list[frozenset[str]] | None = None
    etapes: list[EtapeChargement] = []
    if demande.mission_id is not None:
        camions_mission, blocs_mission, etapes_mission = _deriver_depuis_mission(
            db, entreprise_id, demande.mission_id
        )
        camions = (
            _recuperer_camions_ou_404(db, entreprise_id, demande.camion_ids)
            if demande.camion_ids is not None
            else camions_mission
        )
        blocs = (
            _recuperer_blocs_ou_404(db, entreprise_id, demande.bloc_ids)
            if demande.bloc_ids is not None
            else blocs_mission
        )
        # Les étapes du rejeu visuel (voir phase 11) reflètent toujours les vraies tâches de
        # la mission, indépendamment du choix de scoring ci-dessous.
        etapes = etapes_mission
        if demande.ordre_destinations is not None:
            # L'appelant fournit son propre ordre (texte) : on le respecte tel quel pour le
            # placement — `sequence_retrait` reste désactivée pour ne pas le court-circuiter
            # silencieusement (`engine.placement.placer_blocs` priorise `sequence_retrait`
            # sur `ordre_destinations` s'ils sont fournis tous les deux).
            ordre_destinations = demande.ordre_destinations
        else:
            sequence_retrait = [
                frozenset(str(bloc_id) for bloc_id in groupe)
                for groupe in sequence_retrait_de_la_mission(etapes_mission)
            ]
    else:
        assert demande.camion_ids is not None and demande.bloc_ids is not None
        camions = _recuperer_camions_ou_404(db, entreprise_id, demande.camion_ids)
        blocs = _recuperer_blocs_ou_404(db, entreprise_id, demande.bloc_ids)
        ordre_destinations = demande.ordre_destinations
    # Priorité : marge explicitement fournie dans la requête > préférence personnalisée de
    # l'utilisateur ([phase 5](../docs/phase/phase-5-application-mobile.md), écran Paramètres)
    # > valeur par défaut du moteur.
    marge_cm = (
        demande.marge_cm
        if demande.marge_cm is not None
        else (
            float(utilisateur.marge_cm)
            if utilisateur.marge_cm is not None
            else MARGE_SECURITE_CM_DEFAUT
        )
    )
    marge_volume_ratio = (
        demande.marge_volume_ratio
        if demande.marge_volume_ratio is not None
        else (
            float(utilisateur.marge_volume_ratio)
            if utilisateur.marge_volume_ratio is not None
            else MARGE_SECURITE_VOLUME_RATIO_DEFAUT
        )
    )

    statut, resultat = construire_resultat_calcul(
        camions,
        blocs,
        ordre_destinations,
        marge_cm,
        marge_volume_ratio,
        sequence_retrait=sequence_retrait,
        etapes=etapes or None,
    )

    calcul = CalculORM(
        entreprise_id=entreprise_id,
        lance_par_id=utilisateur.id,
        mission_id=demande.mission_id,
        camion_ids=[str(c.id) for c in camions],
        bloc_ids=[str(b.id) for b in blocs],
        marge_cm=marge_cm,
        marge_volume_ratio=marge_volume_ratio,
        statut=statut,
        resultat=resultat,
    )
    db.add(calcul)
    db.commit()
    db.refresh(calcul)
    return calcul


@router.get("", response_model=list[CalculLecture])
def lister_calculs(
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> list[CalculORM]:
    return list(
        db.scalars(
            select(CalculORM)
            .where(CalculORM.entreprise_id == entreprise_id)
            .order_by(CalculORM.cree_le.desc())
        )
    )


def _get_calcul_ou_404(db: Session, entreprise_id: uuid.UUID, calcul_id: uuid.UUID) -> CalculORM:
    calcul = db.scalar(
        select(CalculORM).where(
            CalculORM.id == calcul_id, CalculORM.entreprise_id == entreprise_id
        )
    )
    if calcul is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Calcul introuvable.")
    return calcul


@router.get("/{calcul_id}", response_model=CalculLecture)
def lire_calcul(
    calcul_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> CalculORM:
    return _get_calcul_ou_404(db, entreprise_id, calcul_id)


def _plan_du_camion_ou_404(calcul: CalculORM, camion_id: uuid.UUID) -> dict[str, object]:
    plans = calcul.resultat.get("plans", {})
    assert isinstance(plans, dict)
    plan = plans.get(str(camion_id))
    if plan is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Aucun plan pour ce camion dans ce calcul.",
        )
    assert isinstance(plan, dict)
    return plan


def _filtrer_par_etape(
    donnees_plan: dict[str, object],
    plan: PlanPlacement,
    couleurs: dict[str, str],
    etape: int | None,
) -> tuple[PlanPlacement, dict[str, str]]:
    """Réduit un plan complet à l'état du chargement après une étape donnée (voir
    [phase 11](../docs/phase/phase-11-rejeu-trajet.md)) — filtre les blocs déjà déposés à ce
    stade, sans jamais recalculer leur position (le moteur ne produit toujours qu'un seul
    plan géométrique statique par camion, voir la limite documentée dans le doc de phase).
    `etape=None` conserve le plan complet, comportement inchangé.
    """
    if etape is None:
        return plan, couleurs
    etapes = donnees_plan.get("etapes", [])
    assert isinstance(etapes, list)
    if etape < 0 or etape >= len(etapes):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Étape introuvable pour ce calcul."
        )
    blocs_a_bord = set(etapes[etape]["blocs_a_bord"])
    plan_filtre = PlanPlacement(
        positions={
            bloc_id: pos for bloc_id, pos in plan.positions.items() if bloc_id in blocs_a_bord
        },
        ordre_chargement=tuple(
            bloc_id for bloc_id in plan.ordre_chargement if bloc_id in blocs_a_bord
        ),
        alertes=(),
    )
    couleurs_filtrees = {
        bloc_id: couleur for bloc_id, couleur in couleurs.items() if bloc_id in blocs_a_bord
    }
    return plan_filtre, couleurs_filtrees


@router.get("/{calcul_id}/camions/{camion_id}/vue-dessus.svg")
def vue_dessus(
    calcul_id: uuid.UUID,
    camion_id: uuid.UUID,
    etape: int | None = None,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> Response:
    calcul = _get_calcul_ou_404(db, entreprise_id, calcul_id)
    donnees_plan = _plan_du_camion_ou_404(calcul, camion_id)
    camion = get_camion_ou_404(db, entreprise_id, camion_id)

    plan = plan_depuis_resultat_stocke(donnees_plan)
    couleurs = donnees_plan["couleurs"]
    assert isinstance(couleurs, dict)
    plan, couleurs = _filtrer_par_etape(donnees_plan, plan, couleurs, etape)
    svg = rendu_vue_dessus(camion_orm_vers_domaine(camion), plan, couleurs)
    return Response(content=svg, media_type="image/svg+xml")


@router.get("/{calcul_id}/camions/{camion_id}/vue-arriere.svg")
def vue_arriere(
    calcul_id: uuid.UUID,
    camion_id: uuid.UUID,
    etape: int | None = None,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> Response:
    calcul = _get_calcul_ou_404(db, entreprise_id, calcul_id)
    donnees_plan = _plan_du_camion_ou_404(calcul, camion_id)
    camion = get_camion_ou_404(db, entreprise_id, camion_id)

    plan = plan_depuis_resultat_stocke(donnees_plan)
    couleurs = donnees_plan["couleurs"]
    assert isinstance(couleurs, dict)
    plan, couleurs = _filtrer_par_etape(donnees_plan, plan, couleurs, etape)
    svg = rendu_vue_arriere(camion_orm_vers_domaine(camion), plan, couleurs)
    return Response(content=svg, media_type="image/svg+xml")
