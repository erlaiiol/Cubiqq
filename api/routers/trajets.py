"""Endpoints CRUD pour les trajets (voir
[phase 6](../docs/phase/phase-6-missions-trajets.md)) — une séquence ordonnée de tâches au
sein d'une mission.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.corbeille import DELAI_RESTAURATION, marquer_cascade_trajet
from api.database import get_db
from api.fiches_pdf import generer_fiche_trajet
from api.marge import marge_trajet
from api.models import (
    DeclarationPerteORM,
    FraisTrajetORM,
    IncidentOperationnelORM,
    ObservationClientORM,
    ObservationLieuORM,
    RoleUtilisateur,
    StatutValidationTerrain,
    Tache,
    Trajet,
    Utilisateur,
)
from api.routers.missions import get_mission_active_ou_404
from api.schemas import (
    DeclarationPerteLecture,
    FraisTrajetEcriture,
    FraisTrajetLecture,
    IncidentOperationnelLecture,
    ObservationClientLecture,
    ObservationLieuLecture,
    TrajetAValiderLecture,
    TrajetEcriture,
    TrajetLecture,
)
from api.security import exiger_role, obtenir_utilisateur_courant
from api.tenant import entreprise_id_courante
from api.valorisation import valeur_trajet

router = APIRouter(prefix="/trajets", tags=["trajets"])

_peut_ecrire = exiger_role(RoleUtilisateur.RESPONSABLE_LOGISTIQUE)


def _get_ou_404(db: Session, entreprise_id: uuid.UUID, trajet_id: uuid.UUID) -> Trajet:
    trajet = db.scalar(
        select(Trajet).where(Trajet.id == trajet_id, Trajet.entreprise_id == entreprise_id)
    )
    if trajet is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trajet introuvable.")
    return trajet


def _lecture_avec_valeur(db: Session, trajet: Trajet, utilisateur: Utilisateur) -> TrajetLecture:
    """`valeur_totale_eur` (voir
    [phase 20](../docs/phase/phase-20-prix-produits-boites-valorisation.md)), même précédent que
    `api/routers/blocs.py::_lecture_avec_valeur`/`api/routers/missions.py::_lecture_avec_valeur`.
    `marge_totale_eur` (voir [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md)) est
    `None` pour un compte `employe` — garde-fou serveur explicite."""
    return TrajetLecture.model_validate(trajet).model_copy(
        update={
            "valeur_totale_eur": valeur_trajet(db, trajet.id),
            "marge_totale_eur": (
                marge_trajet(db, trajet.id)
                if utilisateur.role != RoleUtilisateur.EMPLOYE
                else None
            ),
        }
    )


def get_trajet_actif_ou_404(
    db: Session, entreprise_id: uuid.UUID, trajet_id: uuid.UUID
) -> Trajet:
    """Réutilisé par `api/routers/arrets.py` et `api/routers/taches.py`."""
    trajet = _get_ou_404(db, entreprise_id, trajet_id)
    if trajet.supprime_le is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Ce trajet est dans la corbeille."
        )
    return trajet


@router.post("", response_model=TrajetLecture, status_code=status.HTTP_201_CREATED)
def creer_trajet(
    donnees: TrajetEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(_peut_ecrire),
) -> TrajetLecture:
    get_mission_active_ou_404(db, entreprise_id, donnees.mission_id)
    trajet = Trajet(**donnees.model_dump(), entreprise_id=entreprise_id)
    db.add(trajet)
    db.commit()
    db.refresh(trajet)
    return _lecture_avec_valeur(db, trajet, utilisateur)


@router.get("", response_model=list[TrajetLecture])
def lister_trajets(
    corbeille: bool = False,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(obtenir_utilisateur_courant),
) -> list[TrajetLecture]:
    condition = Trajet.supprime_le.is_not(None) if corbeille else Trajet.supprime_le.is_(None)
    trajets = db.scalars(
        select(Trajet)
        .where(Trajet.entreprise_id == entreprise_id, condition)
        .order_by(Trajet.cree_le)
    )
    return [_lecture_avec_valeur(db, trajet, utilisateur) for trajet in trajets]


@router.get("/{trajet_id}", response_model=TrajetLecture)
def lire_trajet(
    trajet_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(obtenir_utilisateur_courant),
) -> TrajetLecture:
    return _lecture_avec_valeur(db, _get_ou_404(db, entreprise_id, trajet_id), utilisateur)


@router.put("/{trajet_id}", response_model=TrajetLecture)
def modifier_trajet(
    trajet_id: uuid.UUID,
    donnees: TrajetEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(_peut_ecrire),
) -> TrajetLecture:
    get_mission_active_ou_404(db, entreprise_id, donnees.mission_id)
    trajet = _get_ou_404(db, entreprise_id, trajet_id)
    for champ, valeur in donnees.model_dump().items():
        setattr(trajet, champ, valeur)
    db.commit()
    db.refresh(trajet)
    return _lecture_avec_valeur(db, trajet, utilisateur)


@router.delete("/{trajet_id}", response_model=TrajetLecture)
def mettre_a_la_corbeille(
    trajet_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(_peut_ecrire),
) -> TrajetLecture:
    trajet = get_trajet_actif_ou_404(db, entreprise_id, trajet_id)
    quand = datetime.now(UTC)
    trajet.supprime_le = quand
    marquer_cascade_trajet(db, trajet_id, None, quand)
    db.commit()
    db.refresh(trajet)
    return _lecture_avec_valeur(db, trajet, utilisateur)


@router.get("/{trajet_id}/fiche-trajet.pdf")
def fiche_trajet(
    trajet_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> Response:
    """Voir [phase 19](../docs/phase/phase-19-fiches-pdf-logistiques.md) — document imprimable
    indépendant de la fiche client (`api/routers/arrets.py::fiche_client`), jamais fusionné."""
    trajet = get_trajet_actif_ou_404(db, entreprise_id, trajet_id)
    pdf = generer_fiche_trajet(db, trajet)
    return Response(content=pdf, media_type="application/pdf")


@router.post("/{trajet_id}/restaurer", response_model=TrajetLecture)
def restaurer_trajet(
    trajet_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(_peut_ecrire),
) -> TrajetLecture:
    trajet = _get_ou_404(db, entreprise_id, trajet_id)
    if trajet.supprime_le is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Introuvable dans la corbeille."
        )
    if datetime.now(UTC) - trajet.supprime_le > DELAI_RESTAURATION:
        raise HTTPException(
            status_code=status.HTTP_410_GONE, detail="Délai de restauration dépassé."
        )
    ancien = trajet.supprime_le
    trajet.supprime_le = None
    marquer_cascade_trajet(db, trajet_id, ancien, None)
    db.commit()
    db.refresh(trajet)
    return _lecture_avec_valeur(db, trajet, utilisateur)


@router.post(
    "/{trajet_id}/frais",
    response_model=FraisTrajetLecture,
    status_code=status.HTTP_201_CREATED,
)
def creer_frais_trajet(
    trajet_id: uuid.UUID,
    donnees: FraisTrajetEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> FraisTrajetORM:
    """Voir [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md) — un frais divers
    daté et catégorisé (péage, parking, amende), jamais un montant noyé dans un commentaire
    libre. Nourrit `api/marge.py`."""
    get_trajet_actif_ou_404(db, entreprise_id, trajet_id)
    frais = FraisTrajetORM(
        **donnees.model_dump(), trajet_id=trajet_id, entreprise_id=entreprise_id
    )
    db.add(frais)
    db.commit()
    db.refresh(frais)
    return frais


@router.get("/{trajet_id}/frais", response_model=list[FraisTrajetLecture])
def lister_frais_trajet(
    trajet_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> list[FraisTrajetORM]:
    _get_ou_404(db, entreprise_id, trajet_id)
    return list(
        db.scalars(
            select(FraisTrajetORM)
            .where(
                FraisTrajetORM.trajet_id == trajet_id, FraisTrajetORM.entreprise_id == entreprise_id
            )
            .order_by(FraisTrajetORM.constate_le.desc())
        )
    )


@router.get("/{trajet_id}/a-valider", response_model=TrajetAValiderLecture)
def lire_a_valider(
    trajet_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: Utilisateur = Depends(obtenir_utilisateur_courant),
) -> TrajetAValiderLecture:
    """Voir [phase 41](../docs/phase/phase-41-capture-terrain-validation-qr.md) — agrège en une
    seule réponse les quatre types de capture terrain en statut `DECLAREE` rattachés à ce trajet
    (via `tache_id` pour Observation Client/Lieu/Déclaration de perte, `trajet_id` OU `tache_id`
    pour Incident, même OR-pattern que `api/marge.py::cout_incidents_trajet`). C'est l'écran
    ouvert par le scan du QR pointeur affiché sur le mobile de l'employé à la clôture du trajet
    — aucune restriction de rôle au-delà du scoping tenant (en pratique l'écran "à valider" du
    manager, mais pas verrouillé côté serveur, comme les autres GET du projet)."""
    _get_ou_404(db, entreprise_id, trajet_id)
    tache_ids = select(Tache.id).where(Tache.trajet_id == trajet_id)

    observations_client = list(
        db.scalars(
            select(ObservationClientORM).where(
                ObservationClientORM.entreprise_id == entreprise_id,
                ObservationClientORM.statut == StatutValidationTerrain.DECLAREE,
                ObservationClientORM.tache_id.in_(tache_ids),
            )
        )
    )
    observations_lieu = list(
        db.scalars(
            select(ObservationLieuORM).where(
                ObservationLieuORM.entreprise_id == entreprise_id,
                ObservationLieuORM.statut == StatutValidationTerrain.DECLAREE,
                ObservationLieuORM.tache_id.in_(tache_ids),
            )
        )
    )
    incidents = list(
        db.scalars(
            select(IncidentOperationnelORM).where(
                IncidentOperationnelORM.entreprise_id == entreprise_id,
                IncidentOperationnelORM.statut == StatutValidationTerrain.DECLAREE,
                (IncidentOperationnelORM.trajet_id == trajet_id)
                | (IncidentOperationnelORM.tache_id.in_(tache_ids)),
            )
        )
    )
    declarations_perte = list(
        db.scalars(
            select(DeclarationPerteORM).where(
                DeclarationPerteORM.entreprise_id == entreprise_id,
                DeclarationPerteORM.statut == StatutValidationTerrain.DECLAREE,
                DeclarationPerteORM.tache_id.in_(tache_ids),
            )
        )
    )

    return TrajetAValiderLecture(
        observations_client=[
            ObservationClientLecture.model_validate(o) for o in observations_client
        ],
        observations_lieu=[ObservationLieuLecture.model_validate(o) for o in observations_lieu],
        incidents=[IncidentOperationnelLecture.model_validate(i) for i in incidents],
        declarations_perte=[
            DeclarationPerteLecture.model_validate(d) for d in declarations_perte
        ],
    )
