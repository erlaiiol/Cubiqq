"""Endpoints CRUD pour les tâches (voir
[phase 6](../docs/phase/phase-6-missions-trajets.md)) — l'unité de travail concrète d'un
trajet : charger le camion, déposer ou récupérer des blocs à un arrêt, ou décharger le camion.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.corbeille import DELAI_RESTAURATION
from api.database import get_db
from api.models import BlocORM, CamionORM, Employe, Mission, RoleUtilisateur, Tache, Utilisateur
from api.ressources import avertissements_affectation_tache
from api.routers.arrets import get_arret_actif_ou_404
from api.routers.camions import get_camion_ou_404
from api.routers.employes import get_employes_actifs_ou_404
from api.routers.trajets import get_trajet_actif_ou_404
from api.schemas import TacheEcriture, TacheLecture
from api.security import exiger_role, obtenir_utilisateur_courant
from api.stock_produits import avertissements_rupture_pour_tache
from api.tenant import entreprise_id_courante

router = APIRouter(prefix="/taches", tags=["taches"])

_peut_ecrire = exiger_role(RoleUtilisateur.RESPONSABLE_LOGISTIQUE)


def _get_ou_404(db: Session, entreprise_id: uuid.UUID, tache_id: uuid.UUID) -> Tache:
    tache = db.scalar(
        select(Tache).where(Tache.id == tache_id, Tache.entreprise_id == entreprise_id)
    )
    if tache is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tâche introuvable.")
    return tache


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
    return lignes


def _verifier_execute_par_appartient_a_la_mission(
    db: Session, entreprise_id: uuid.UUID, mission_id: uuid.UUID, employe_id: uuid.UUID
) -> None:
    """`execute_par_id` doit être un employé affecté à la mission de la tâche (voir
    [phase 29](../docs/phase/phase-29-historique-valeur-client.md)) — pas n'importe quel
    employé de l'entreprise, sous peine de rendre l'historique "employés rencontrés" faux."""
    get_employes_actifs_ou_404(db, entreprise_id, [employe_id])
    mission = db.get(Mission, mission_id)
    assert mission is not None
    if employe_id not in {employe.id for employe in mission.employes}:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Cet employé n'est pas affecté à la mission de cette tâche.",
        )


def _figer_couts_execution(
    db: Session, tache: Tache, camion: CamionORM, execute_par_id: uuid.UUID | None
) -> None:
    """Capture les coûts courants (voir
    [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md)) au moment précis où
    `debute_le` est renseigné pour la première fois — jamais recapturés ensuite, même principe
    que le prix figé sur une ligne de composition (phase 30) : l'exécutant ou le camion réel
    peuvent encore changer après ce point, jamais les coûts déjà figés."""
    tache.cout_camion_par_km_eur = camion.cout_par_km_eur
    tache.cout_camion_fixe_journalier_eur = camion.cout_fixe_journalier_eur
    if execute_par_id is not None:
        employe = db.get(Employe, execute_par_id)
        if employe is not None:
            tache.cout_horaire_execution_eur = employe.taux_horaire_eur


def _appliquer_donnees(
    db: Session, entreprise_id: uuid.UUID, tache: Tache, donnees: TacheEcriture
) -> None:
    trajet = get_trajet_actif_ou_404(db, entreprise_id, donnees.trajet_id)
    camion = get_camion_ou_404(db, entreprise_id, donnees.camion_id)
    if donnees.arret_id is not None:
        get_arret_actif_ou_404(db, entreprise_id, donnees.arret_id)
    if donnees.execute_par_id is not None:
        _verifier_execute_par_appartient_a_la_mission(
            db, entreprise_id, trajet.mission_id, donnees.execute_par_id
        )
    blocs = _recuperer_blocs_ou_404(db, entreprise_id, donnees.bloc_ids)

    debute_le_nouvellement_renseigne = tache.debute_le is None and donnees.debute_le is not None

    tache.trajet_id = donnees.trajet_id
    tache.type_tache = donnees.type_tache
    tache.rang = donnees.rang
    tache.camion_id = donnees.camion_id
    tache.arret_id = donnees.arret_id
    tache.execute_par_id = donnees.execute_par_id
    tache.debute_le = donnees.debute_le
    tache.termine_le = donnees.termine_le
    tache.blocs = blocs

    if debute_le_nouvellement_renseigne:
        _figer_couts_execution(db, tache, camion, donnees.execute_par_id)


def _lecture_avec_avertissements(
    db: Session, entreprise_id: uuid.UUID, tache: Tache
) -> TacheLecture:
    """`avertissements_stock` (voir
    [phase 18](../docs/phase/phase-18-disponibilite-stock-produit.md)) dépend d'une requête DB
    supplémentaire, pas d'un simple attribut relationnel — calculé ici plutôt qu'en `@property`
    ORM (même principe que `Mission.employe_ids`/`Tache.bloc_ids`, mais pour un champ qui ne
    peut pas être une propriété synchrone sans session)."""
    return TacheLecture.model_validate(tache).model_copy(
        update={
            "avertissements_stock": avertissements_rupture_pour_tache(db, entreprise_id, tache),
            "avertissements_ressources": avertissements_affectation_tache(
                db, entreprise_id, tache
            ),
        }
    )


@router.post("", response_model=TacheLecture, status_code=status.HTTP_201_CREATED)
def creer_tache(
    donnees: TacheEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> TacheLecture:
    tache = Tache(entreprise_id=entreprise_id)
    _appliquer_donnees(db, entreprise_id, tache, donnees)
    db.add(tache)
    db.commit()
    db.refresh(tache)
    return _lecture_avec_avertissements(db, entreprise_id, tache)


def _masquer_couts_si_employe(lecture: TacheLecture, utilisateur: Utilisateur) -> TacheLecture:
    """Voir [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md) — les coûts figés
    dérivent du taux horaire de l'exécutant, une donnée sensible : invisibles au rôle
    `employe`, garde-fou serveur explicite (pas seulement une omission côté UI)."""
    if utilisateur.role != RoleUtilisateur.EMPLOYE:
        return lecture
    return lecture.model_copy(
        update={
            "cout_horaire_execution_eur": None,
            "cout_camion_par_km_eur": None,
            "cout_camion_fixe_journalier_eur": None,
        }
    )


@router.get("", response_model=list[TacheLecture])
def lister_taches(
    corbeille: bool = False,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(obtenir_utilisateur_courant),
) -> list[TacheLecture]:
    condition = Tache.supprime_le.is_not(None) if corbeille else Tache.supprime_le.is_(None)
    taches = db.scalars(
        select(Tache)
        .where(Tache.entreprise_id == entreprise_id, condition)
        .order_by(Tache.rang)
    )
    return [
        _masquer_couts_si_employe(TacheLecture.model_validate(tache), utilisateur)
        for tache in taches
    ]


@router.get("/{tache_id}", response_model=TacheLecture)
def lire_tache(
    tache_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(obtenir_utilisateur_courant),
) -> TacheLecture:
    tache = _get_ou_404(db, entreprise_id, tache_id)
    return _masquer_couts_si_employe(TacheLecture.model_validate(tache), utilisateur)


@router.put("/{tache_id}", response_model=TacheLecture)
def modifier_tache(
    tache_id: uuid.UUID,
    donnees: TacheEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> TacheLecture:
    tache = _get_ou_404(db, entreprise_id, tache_id)
    _appliquer_donnees(db, entreprise_id, tache, donnees)
    db.commit()
    db.refresh(tache)
    return _lecture_avec_avertissements(db, entreprise_id, tache)


@router.delete("/{tache_id}", response_model=TacheLecture)
def mettre_a_la_corbeille(
    tache_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> Tache:
    tache = _get_ou_404(db, entreprise_id, tache_id)
    if tache.supprime_le is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Cette tâche est déjà à la corbeille."
        )
    tache.supprime_le = datetime.now(UTC)
    db.commit()
    db.refresh(tache)
    return tache


@router.post("/{tache_id}/restaurer", response_model=TacheLecture)
def restaurer_tache(
    tache_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> Tache:
    tache = _get_ou_404(db, entreprise_id, tache_id)
    if tache.supprime_le is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Introuvable dans la corbeille."
        )
    if datetime.now(UTC) - tache.supprime_le > DELAI_RESTAURATION:
        raise HTTPException(
            status_code=status.HTTP_410_GONE, detail="Délai de restauration dépassé."
        )
    tache.supprime_le = None
    db.commit()
    db.refresh(tache)
    return tache
