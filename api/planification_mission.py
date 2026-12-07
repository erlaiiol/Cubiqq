"""Planification automatique d'une mission (voir
[phase 13](../docs/phase/phase-13-planification-automatique.md)) : à partir d'une sélection de
blocs, d'un pool de camions candidats et d'une liste ordonnée d'arrêts, génère le trajet/les
arrêts/les tâches nécessaires — le nombre de camions réellement utilisés et le placement
bloc → camion viennent de `api/engine_adapters.py::construire_resultat_calcul` (déjà utilisé
par le calcul ad hoc, aucun nouvel algorithme ici), pas d'une logique métier propre à ce
module. Réservé à une mission fraîchement créée, sans trajet actif existant.
"""

from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.engine_adapters import construire_resultat_calcul
from api.models import (
    Arret,
    BlocORM,
    CalculORM,
    CamionORM,
    StatutCalcul,
    StatutCamion,
    Tache,
    Trajet,
    TypeTache,
    Utilisateur,
)
from api.routers.missions import get_mission_active_ou_404
from engine.validation import MARGE_SECURITE_CM_DEFAUT, MARGE_SECURITE_VOLUME_RATIO_DEFAUT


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


def planifier_mission_automatiquement(
    db: Session,
    entreprise_id: uuid.UUID,
    mission_id: uuid.UUID,
    bloc_ids: list[uuid.UUID],
    camion_ids_disponibles: list[uuid.UUID],
    arrets: list[str],
    utilisateur: Utilisateur,
) -> CalculORM:
    mission = get_mission_active_ou_404(db, entreprise_id, mission_id)

    trajet_existant = db.scalar(
        select(Trajet).where(Trajet.mission_id == mission_id, Trajet.supprime_le.is_(None))
    )
    if trajet_existant is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Cette mission a déjà un trajet — la planification automatique ne s'applique "
                "qu'à une mission fraîchement créée, sans trajet."
            ),
        )

    blocs = _recuperer_blocs_ou_404(db, entreprise_id, bloc_ids)
    camions_demandes = _recuperer_camions_ou_404(db, entreprise_id, camion_ids_disponibles)
    # Un camion en maintenance/hors service n'est jamais candidat à la planification
    # automatique (voir [phase 31](../docs/phase/phase-31-aptitude-disponibilite-ressources.md))
    # — exclusion silencieuse du pool, pas une erreur : cohérent avec "reste consultable mais
    # n'apparaît plus dans les listes de candidats", pas un refus serveur.
    camions = [c for c in camions_demandes if c.statut == StatutCamion.EN_SERVICE]

    libelles = [libelle.strip() for libelle in arrets]
    if any(not libelle for libelle in libelles):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Un arrêt ne peut pas avoir un libellé vide.",
        )
    if len(set(libelles)) != len(libelles):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Les arrêts fournis contiennent des doublons.",
        )

    sans_correspondance = [
        bloc.identifiant for bloc in blocs if bloc.destination.strip() not in libelles
    ]
    if sans_correspondance:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                "Bloc(s) dont la destination ne correspond à aucun arrêt fourni : "
                f"{', '.join(sans_correspondance)}."
            ),
        )

    marge_cm = (
        float(utilisateur.marge_cm)
        if utilisateur.marge_cm is not None
        else MARGE_SECURITE_CM_DEFAUT
    )
    marge_volume_ratio = (
        float(utilisateur.marge_volume_ratio)
        if utilisateur.marge_volume_ratio is not None
        else MARGE_SECURITE_VOLUME_RATIO_DEFAUT
    )

    statut, resultat = construire_resultat_calcul(
        camions, blocs, libelles, marge_cm, marge_volume_ratio
    )
    blocs_non_affectes = resultat["blocs_non_affectes"]
    assert isinstance(blocs_non_affectes, list)
    if statut != StatutCalcul.SUCCES or blocs_non_affectes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                "Impossible de charger tous les blocs sélectionnés, même en utilisant tous "
                "les camions disponibles."
            ),
        )

    affectation = resultat["affectation"]
    assert isinstance(affectation, dict)
    camions_utilises = resultat["camions_utilises"]
    assert isinstance(camions_utilises, list)
    blocs_par_id = {str(bloc.id): bloc for bloc in blocs}

    trajet = Trajet(mission_id=mission.id, nom="Trajet", entreprise_id=entreprise_id)
    db.add(trajet)
    db.flush()

    arrets_crees = []
    for rang, libelle in enumerate(libelles):
        arret = Arret(
            trajet_id=trajet.id, libelle=libelle, rang=rang, entreprise_id=entreprise_id
        )
        db.add(arret)
        arrets_crees.append(arret)
    db.flush()

    rang_tache = 0
    for camion_id_str in sorted(camions_utilises):
        blocs_du_camion = [
            blocs_par_id[bloc_id] for bloc_id, cid in affectation.items() if cid == camion_id_str
        ]
        db.add(
            Tache(
                trajet_id=trajet.id,
                type_tache=TypeTache.CHARGEMENT,
                rang=rang_tache,
                camion_id=uuid.UUID(camion_id_str),
                arret_id=None,
                blocs=blocs_du_camion,
                entreprise_id=entreprise_id,
            )
        )
        rang_tache += 1

        for arret, libelle in zip(arrets_crees, libelles, strict=True):
            blocs_a_deposer = [
                bloc for bloc in blocs_du_camion if bloc.destination.strip() == libelle
            ]
            if not blocs_a_deposer:
                continue
            db.add(
                Tache(
                    trajet_id=trajet.id,
                    type_tache=TypeTache.DEPOT,
                    rang=rang_tache,
                    camion_id=uuid.UUID(camion_id_str),
                    arret_id=arret.id,
                    blocs=blocs_a_deposer,
                    entreprise_id=entreprise_id,
                )
            )
            rang_tache += 1

    calcul = CalculORM(
        entreprise_id=entreprise_id,
        lance_par_id=utilisateur.id,
        mission_id=mission.id,
        camion_ids=sorted(camions_utilises),
        bloc_ids=[str(bloc.id) for bloc in blocs],
        marge_cm=marge_cm,
        marge_volume_ratio=marge_volume_ratio,
        statut=statut,
        resultat=resultat,
    )
    db.add(calcul)
    db.commit()
    db.refresh(calcul)
    return calcul
