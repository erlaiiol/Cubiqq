"""Endpoints pour la déclaration de perte produit (voir
[phase 40](../../docs/phase/phase-40-declaration-perte-produit.md)) — un employé de terrain
déclare une perte structurée (produit + quantité) sur une tâche de dépôt/récupération ; cette
déclaration n'affecte le stock ni la marge tant qu'elle n'est pas validée par un
`RESPONSABLE_LOGISTIQUE`.

Entité dédiée, distincte du journal d'incidents opérationnels (phase 34) — pas de génération
automatique d'un `IncidentOperationnelORM` à la validation, pas de corbeille (`REJETEE` sert
déjà de trace permanente).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.composition import lignes_depuis_composition
from api.database import get_db
from api.models import (
    DeclarationPerteORM,
    ProduitORM,
    RoleUtilisateur,
    StatutValidationTerrain,
    Tache,
    TypeTache,
    Utilisateur,
)
from api.schemas import (
    DeclarationPerteEcriture,
    DeclarationPerteLecture,
    DeclarationPerteRejetEcriture,
)
from api.security import exiger_role, obtenir_utilisateur_courant
from api.tenant import entreprise_id_courante

router = APIRouter(prefix="/declarations-perte", tags=["declarations-perte"])

_peut_declarer = exiger_role(RoleUtilisateur.EMPLOYE, RoleUtilisateur.RESPONSABLE_LOGISTIQUE)
_peut_valider = exiger_role(RoleUtilisateur.RESPONSABLE_LOGISTIQUE)

_TYPES_TACHE_AUTORISES = (TypeTache.DEPOT, TypeTache.RECUPERATION)


@dataclass
class _LigneDeclaree:
    produit_id: str
    quantite_perdue: int
    prix_achat_unitaire_eur_au_moment: float | None


def _lignes_depuis_declaration(lignes: list[dict[str, object]]) -> list[_LigneDeclaree]:
    """`lignes` n'est jamais écrit que par ce routeur — les `assert` ci-dessous ne font que le
    confirmer à mypy, même précédent que `api/composition.py::lignes_depuis_composition`."""
    resultat: list[_LigneDeclaree] = []
    for ligne in lignes:
        produit_id = ligne["produit_id"]
        quantite_perdue = ligne["quantite_perdue"]
        prix = ligne.get("prix_achat_unitaire_eur_au_moment")
        assert isinstance(produit_id, str)
        assert isinstance(quantite_perdue, int)
        assert prix is None or isinstance(prix, (int, float))
        resultat.append(
            _LigneDeclaree(
                produit_id=produit_id,
                quantite_perdue=quantite_perdue,
                prix_achat_unitaire_eur_au_moment=(
                    float(prix) if prix is not None else None
                ),
            )
        )
    return resultat


def _get_tache_declarable_ou_erreur(
    db: Session, entreprise_id: uuid.UUID, tache_id: uuid.UUID
) -> Tache:
    """Une tâche de dépôt/récupération, active, de l'entreprise courante — jamais un chargement/
    déchargement (voir décision 1 de la phase 40 : cohérent avec la fiche client PDF, générée
    par tâche/arrêt)."""
    tache = db.scalar(
        select(Tache).where(
            Tache.id == tache_id,
            Tache.entreprise_id == entreprise_id,
            Tache.supprime_le.is_(None),
        )
    )
    if tache is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tâche introuvable.")
    if tache.type_tache not in _TYPES_TACHE_AUTORISES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Une perte ne peut être déclarée que sur une tâche de dépôt ou de "
            "récupération.",
        )
    return tache


def _verifier_produits_de_la_tache_ou_422(tache: Tache, donnees: DeclarationPerteEcriture) -> None:
    """Chaque `produit_id` déclaré doit apparaître dans la composition d'au moins un bloc de la
    tâche — jamais un produit arbitraire (voir décision 1/3 de la phase 40)."""
    produits_de_la_tache: set[str] = set()
    for bloc in tache.blocs:
        for ligne_composition in lignes_depuis_composition(bloc.composition):
            produits_de_la_tache.add(ligne_composition.produit_id)

    for ligne_declaree in donnees.lignes:
        if str(ligne_declaree.produit_id) not in produits_de_la_tache:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Le produit {ligne_declaree.produit_id} n'appartient à aucun bloc de "
                "cette tâche.",
            )


def _lignes_vers_jsonb(donnees: DeclarationPerteEcriture) -> list[dict[str, object]]:
    return [
        {"produit_id": str(ligne.produit_id), "quantite_perdue": ligne.quantite_perdue}
        for ligne in donnees.lignes
    ]


def _get_ou_404(
    db: Session, entreprise_id: uuid.UUID, declaration_id: uuid.UUID
) -> DeclarationPerteORM:
    declaration = db.scalar(
        select(DeclarationPerteORM).where(
            DeclarationPerteORM.id == declaration_id,
            DeclarationPerteORM.entreprise_id == entreprise_id,
        )
    )
    if declaration is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Déclaration de perte introuvable."
        )
    return declaration


@router.post("", response_model=DeclarationPerteLecture, status_code=status.HTTP_201_CREATED)
def creer_declaration_perte(
    donnees: DeclarationPerteEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(_peut_declarer),
) -> DeclarationPerteORM:
    tache = _get_tache_declarable_ou_erreur(db, entreprise_id, donnees.tache_id)
    _verifier_produits_de_la_tache_ou_422(tache, donnees)
    declaration = DeclarationPerteORM(
        entreprise_id=entreprise_id,
        tache_id=donnees.tache_id,
        lignes=_lignes_vers_jsonb(donnees),
        statut=StatutValidationTerrain.DECLAREE,
        declare_par_id=utilisateur.id,
    )
    db.add(declaration)
    db.commit()
    db.refresh(declaration)
    return declaration


@router.get("", response_model=list[DeclarationPerteLecture])
def lister_declarations_perte(
    tache_id: uuid.UUID | None = None,
    statut: StatutValidationTerrain | None = None,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: Utilisateur = Depends(obtenir_utilisateur_courant),
) -> list[DeclarationPerteORM]:
    conditions = [DeclarationPerteORM.entreprise_id == entreprise_id]
    if tache_id is not None:
        conditions.append(DeclarationPerteORM.tache_id == tache_id)
    if statut is not None:
        conditions.append(DeclarationPerteORM.statut == statut)
    return list(
        db.scalars(
            select(DeclarationPerteORM)
            .where(*conditions)
            .order_by(DeclarationPerteORM.declare_le.desc())
        )
    )


@router.get("/{declaration_id}", response_model=DeclarationPerteLecture)
def lire_declaration_perte(
    declaration_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: Utilisateur = Depends(obtenir_utilisateur_courant),
) -> DeclarationPerteORM:
    return _get_ou_404(db, entreprise_id, declaration_id)


@router.put("/{declaration_id}", response_model=DeclarationPerteLecture)
def modifier_declaration_perte(
    declaration_id: uuid.UUID,
    donnees: DeclarationPerteEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(_peut_declarer),
) -> DeclarationPerteORM:
    declaration = _get_ou_404(db, entreprise_id, declaration_id)
    if declaration.statut != StatutValidationTerrain.DECLAREE:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cette déclaration a déjà été validée ou rejetée.",
        )
    if (
        utilisateur.id != declaration.declare_par_id
        and utilisateur.role != RoleUtilisateur.RESPONSABLE_LOGISTIQUE
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Seul l'auteur de la déclaration ou un responsable logistique peut la "
            "modifier.",
        )
    tache = _get_tache_declarable_ou_erreur(db, entreprise_id, donnees.tache_id)
    _verifier_produits_de_la_tache_ou_422(tache, donnees)
    declaration.tache_id = donnees.tache_id
    declaration.lignes = _lignes_vers_jsonb(donnees)
    db.commit()
    db.refresh(declaration)
    return declaration


@router.post("/{declaration_id}/valider", response_model=DeclarationPerteLecture)
def valider_declaration_perte(
    declaration_id: uuid.UUID,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(_peut_valider),
) -> DeclarationPerteORM:
    """Décrémente `Produit.stock_total` (clamp à 0, même garde-fou que
    `api/routers/missions.py::_ajuster_stock_produits`) et fige `cout_total_eur` à partir du
    prix d'achat courant de chaque produit — jamais recalculé ensuite (voir décision 7 de la
    phase 40)."""
    declaration = _get_ou_404(db, entreprise_id, declaration_id)
    if declaration.statut != StatutValidationTerrain.DECLAREE:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Seule une déclaration en attente peut être validée.",
        )

    lignes = _lignes_depuis_declaration(declaration.lignes)
    lignes_figees: list[dict[str, object]] = []
    cout_total = 0.0
    for ligne in lignes:
        produit = db.get(ProduitORM, uuid.UUID(ligne.produit_id))
        prix_achat = float(produit.prix_achat_unitaire_eur) if produit is not None else 0.0
        if produit is not None:
            produit.stock_total = max(0, produit.stock_total - ligne.quantite_perdue)
            cout_total += ligne.quantite_perdue * prix_achat
        lignes_figees.append(
            {
                "produit_id": ligne.produit_id,
                "quantite_perdue": ligne.quantite_perdue,
                "prix_achat_unitaire_eur_au_moment": prix_achat,
            }
        )

    declaration.lignes = lignes_figees
    declaration.cout_total_eur = cout_total
    declaration.statut = StatutValidationTerrain.VALIDEE
    declaration.valide_par_id = utilisateur.id
    declaration.valide_le = datetime.now(UTC)
    db.commit()
    db.refresh(declaration)
    return declaration


@router.post("/{declaration_id}/rejeter", response_model=DeclarationPerteLecture)
def rejeter_declaration_perte(
    declaration_id: uuid.UUID,
    donnees: DeclarationPerteRejetEcriture,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    utilisateur: Utilisateur = Depends(_peut_valider),
) -> DeclarationPerteORM:
    declaration = _get_ou_404(db, entreprise_id, declaration_id)
    if declaration.statut != StatutValidationTerrain.DECLAREE:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Seule une déclaration en attente peut être rejetée.",
        )
    declaration.statut = StatutValidationTerrain.REJETEE
    declaration.valide_par_id = utilisateur.id
    declaration.valide_le = datetime.now(UTC)
    declaration.commentaire_rejet = donnees.commentaire_rejet
    db.commit()
    db.refresh(declaration)
    return declaration
