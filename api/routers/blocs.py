from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.composition import charger_catalogue, stock_utilise_par_boite
from api.corbeille import DELAI_RESTAURATION
from api.database import get_db
from api.models import BlocORM, RoleUtilisateur
from api.routers.camions import get_camion_ou_404
from api.routers.lieux import get_lieu_ou_404
from api.routers.produits import get_produit_ou_404
from api.schemas import (
    AllocationBoiteLecture,
    BlocEcriture,
    BlocLecture,
    EstimationCompositionEntree,
    EstimationCompositionSortie,
)
from api.security import exiger_role
from api.tenant import entreprise_id_courante
from api.valorisation import valeur_bloc
from engine.composition import LigneComposition, allouer_et_estimer
from engine.models import Bloc as BlocDomaine

router = APIRouter(prefix="/blocs", tags=["blocs"])

_peut_ecrire = exiger_role(RoleUtilisateur.RESPONSABLE_LOGISTIQUE)


def _composition_vers_jsonb(
    db: Session, entreprise_id: uuid.UUID, donnees: BlocEcriture
) -> list[dict[str, object]]:
    """`LigneCompositionBloc.produit_id` est un `uuid.UUID` côté Pydantic mais doit être stocké
    comme `str` dans la colonne JSONB `BlocORM.composition` (même précédent que
    `CalculORM.camion_ids: list[str]`) — `model_dump()` seul ne suffit pas ici.

    Capture aussi le couple prix d'achat/de vente courant du produit au moment de l'écriture
    (`prix_achat_unitaire_eur_au_moment`/`prix_vente_unitaire_eur_au_moment`, voir
    [phase 30](../docs/phase/phase-30-historisation-prix.md)/
    [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md)) : jamais fourni par le
    client (`LigneCompositionBloc` ne porte pas ces champs en entrée), pour empêcher qu'un
    client falsifie une valeur historique. La résolution du produit ici sert aussi de
    validation d'existence/tenant (même rôle que le reste de `_verifier_references_ou_404`) —
    pas de requête dupliquée.
    """
    lignes = []
    for ligne in donnees.composition:
        produit = get_produit_ou_404(db, entreprise_id, ligne.produit_id)
        lignes.append(
            {
                "produit_id": str(ligne.produit_id),
                "quantite": ligne.quantite,
                "prix_achat_unitaire_eur_au_moment": float(produit.prix_achat_unitaire_eur),
                "prix_vente_unitaire_eur_au_moment": float(produit.prix_vente_unitaire_eur),
            }
        )
    return lignes


def _donnees_vers_bloc_orm(
    db: Session, entreprise_id: uuid.UUID, donnees: BlocEcriture
) -> dict[str, object]:
    champs = donnees.model_dump(exclude={"composition"})
    champs["composition"] = _composition_vers_jsonb(db, entreprise_id, donnees)
    return champs


def _verifier_references_ou_404(
    db: Session, entreprise_id: uuid.UUID, donnees: BlocEcriture
) -> None:
    """Valide que `camion_id` et chaque `produit_id` de la composition appartiennent à
    l'entreprise courante (voir [phase 24](../docs/phase/phase-24-multi-tenant-fondations.md))
    — sans quoi un bloc pourrait référencer une ressource d'une autre entreprise, une fuite
    d'isolation non couverte par la seule contrainte `FOREIGN KEY` (qui ne connaît pas le
    tenant) : `api/valorisation.py`/`api/fiches_pdf.py` relisent ces `produit_id` sans filtre
    de tenant, en confiance dans le fait qu'ils ont été validés ici à l'écriture. Les
    `produit_id` de la composition sont validés par `_composition_vers_jsonb`, appelé juste
    après (elle a de toute façon besoin de charger chaque produit pour figer son prix, voir
    [phase 30](../docs/phase/phase-30-historisation-prix.md)) — pas de requête dupliquée.
    """
    if donnees.camion_id is not None:
        get_camion_ou_404(db, entreprise_id, donnees.camion_id)
    if donnees.lieu_id is not None:
        get_lieu_ou_404(db, entreprise_id, donnees.lieu_id)


def _valider_invariants(donnees: BlocEcriture) -> None:
    """Réutilise les invariants du domaine ([phase 1](../docs/phase/phase-1-modele-donnees.md))
    en construisant un `Bloc` transitoire — ne jamais dupliquer les règles de validation.
    """
    BlocDomaine(
        id="validation",
        type_mobilite=donnees.type_mobilite,
        longueur_cm=donnees.longueur_cm,
        largeur_cm=donnees.largeur_cm,
        hauteur_cm=donnees.hauteur_cm,
        poids_kg=donnees.poids_kg,
        destination=donnees.destination,
        orientation_autorisee=donnees.orientation_autorisee,
        empilable=donnees.empilable,
        charge_max_supportee_kg=donnees.charge_max_supportee_kg,
        fixation_contenu=donnees.fixation_contenu,
        contraintes=tuple(donnees.contraintes),
        volume_m3=donnees.volume_m3,
    )


def _get_ou_404(db: Session, entreprise_id: uuid.UUID, bloc_id: uuid.UUID) -> BlocORM:
    bloc = db.scalar(
        select(BlocORM).where(BlocORM.id == bloc_id, BlocORM.entreprise_id == entreprise_id)
    )
    if bloc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bloc introuvable.")
    return bloc


def get_bloc_actif_ou_404(
    db: Session, entreprise_id: uuid.UUID, bloc_id: uuid.UUID
) -> BlocORM:
    """Réutilisé par `api/routers/calculs.py` pour valider un bloc en mode ad hoc."""
    bloc = _get_ou_404(db, entreprise_id, bloc_id)
    if bloc.supprime_le is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Ce bloc est dans la corbeille."
        )
    return bloc


def _lecture_avec_valeur(bloc: BlocORM) -> BlocLecture:
    """`valeur_totale_eur` (voir
    [phase 20](../docs/phase/phase-20-prix-produits-boites-valorisation.md)) est dérivé de
    `composition` — calculé ici plutôt qu'en `@property` ORM, même précédent que
    `api/routers/taches.py::_lecture_avec_avertissements`."""
    return BlocLecture.model_validate(bloc).model_copy(
        update={"valeur_totale_eur": valeur_bloc(bloc)}
    )


@router.post("", response_model=BlocLecture, status_code=status.HTTP_201_CREATED)
def creer_bloc(
    donnees: BlocEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> BlocLecture:
    _valider_invariants(donnees)
    _verifier_references_ou_404(db, entreprise_id, donnees)
    bloc = BlocORM(
        **_donnees_vers_bloc_orm(db, entreprise_id, donnees), entreprise_id=entreprise_id
    )
    db.add(bloc)
    db.commit()
    db.refresh(bloc)
    return _lecture_avec_valeur(bloc)


@router.get("", response_model=list[BlocLecture])
def lister_blocs(
    corbeille: bool = False,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> list[BlocLecture]:
    condition = BlocORM.supprime_le.is_not(None) if corbeille else BlocORM.supprime_le.is_(None)
    blocs = db.scalars(
        select(BlocORM)
        .where(BlocORM.entreprise_id == entreprise_id, condition)
        .order_by(BlocORM.identifiant)
    )
    return [_lecture_avec_valeur(bloc) for bloc in blocs]


@router.get("/{bloc_id}", response_model=BlocLecture)
def lire_bloc(
    bloc_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
) -> BlocLecture:
    return _lecture_avec_valeur(_get_ou_404(db, entreprise_id, bloc_id))


@router.put("/{bloc_id}", response_model=BlocLecture)
def modifier_bloc(
    bloc_id: uuid.UUID,
    donnees: BlocEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> BlocLecture:
    _valider_invariants(donnees)
    _verifier_references_ou_404(db, entreprise_id, donnees)
    bloc = _get_ou_404(db, entreprise_id, bloc_id)
    for champ, valeur in _donnees_vers_bloc_orm(db, entreprise_id, donnees).items():
        setattr(bloc, champ, valeur)
    db.commit()
    db.refresh(bloc)
    return _lecture_avec_valeur(bloc)


@router.post("/estimer-composition", response_model=EstimationCompositionSortie)
def estimer_composition(
    donnees: EstimationCompositionEntree,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> EstimationCompositionSortie:
    """Devine la taille/le poids d'un bloc à partir d'une composition produits/quantités (voir
    [phase 17](../docs/phase/phase-17-produits-et-boites.md)) — ne modifie jamais un bloc en
    base, se contente de pré-remplir le formulaire côté app ; toujours modifiable à la main.
    """
    produits, boites = charger_catalogue(db, entreprise_id)
    lignes = [
        LigneComposition(produit_id=str(ligne.produit_id), quantite=ligne.quantite)
        for ligne in donnees.composition
    ]
    for ligne in lignes:
        if ligne.produit_id not in produits:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Produit {ligne.produit_id} introuvable ou à la corbeille.",
            )

    resultat = allouer_et_estimer(lignes, produits, boites)

    stock_utilise_ailleurs = stock_utilise_par_boite(
        db, entreprise_id, produits, boites, donnees.bloc_id_exclu
    )
    boites_par_id = {b.id: b for b in boites}
    usage_nouveau: dict[str, int] = {}
    for allocation in resultat.allocations:
        usage_nouveau[allocation.boite_id] = (
            usage_nouveau.get(allocation.boite_id, 0) + allocation.nombre_boites
        )

    avertissements: list[str] = []
    for boite_id, nombre_utilise_ici in usage_nouveau.items():
        total_utilise = stock_utilise_ailleurs.get(boite_id, 0) + nombre_utilise_ici
        stock_total = boites_par_id[boite_id].stock_total
        if total_utilise > stock_total:
            avertissements.append(
                f"Stock de boîtes insuffisant : {total_utilise} boîte(s) nécessaires "
                f"(tous blocs actifs confondus) pour {stock_total} en stock — estimation "
                "indicative, à vérifier sur le terrain."
            )

    return EstimationCompositionSortie(
        longueur_cm=resultat.longueur_cm,
        largeur_cm=resultat.largeur_cm,
        hauteur_cm=resultat.hauteur_cm,
        poids_kg=resultat.poids_kg,
        allocations=[
            AllocationBoiteLecture(
                boite_id=uuid.UUID(a.boite_id),
                produit_id=uuid.UUID(a.produit_id),
                nombre_boites=a.nombre_boites,
            )
            for a in resultat.allocations
        ],
        avertissements=avertissements,
    )


@router.delete("/{bloc_id}", response_model=BlocLecture)
def mettre_a_la_corbeille(
    bloc_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> BlocLecture:
    bloc = get_bloc_actif_ou_404(db, entreprise_id, bloc_id)
    bloc.supprime_le = datetime.now(UTC)
    db.commit()
    db.refresh(bloc)
    return _lecture_avec_valeur(bloc)


@router.post("/{bloc_id}/restaurer", response_model=BlocLecture)
def restaurer_bloc(
    bloc_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_ecrire),
) -> BlocLecture:
    bloc = _get_ou_404(db, entreprise_id, bloc_id)
    if bloc.supprime_le is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Introuvable dans la corbeille."
        )
    if datetime.now(UTC) - bloc.supprime_le > DELAI_RESTAURATION:
        raise HTTPException(
            status_code=status.HTTP_410_GONE, detail="Délai de restauration dépassé."
        )
    bloc.supprime_le = None
    db.commit()
    db.refresh(bloc)
    return _lecture_avec_valeur(bloc)
