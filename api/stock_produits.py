"""Disponibilité datée du stock de produits (voir
[phase 18](../docs/phase/phase-18-disponibilite-stock-produit.md)) — même rôle que
`api/mission_taches.py`/`api/composition.py` : évite de dupliquer la traversée
missions→trajets→tâches ou le décodage de `Bloc.composition` à chaque appelant.

Principe : `Produit.stock_total` (voir [phase 17](../docs/phase/phase-17-produits-et-boites.md))
est la vérité à l'instant présent, ajustée automatiquement à la clôture d'une mission (voir
`api/routers/missions.py::cloturer_mission`). Les missions encore actives (`PLANIFIEE`/
`EN_COURS`) représentent des mouvements *futurs* qu'il faut projeter par-dessus ce solde pour
savoir si une nouvelle tâche de dépôt pourra être honorée à sa date.
"""

from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from api.composition import lignes_depuis_composition
from api.mission_taches import blocs_par_type_tache_de_la_mission
from api.models import (
    BlocORM,
    Journee,
    Mission,
    ProduitORM,
    StatutMission,
    Tache,
    Trajet,
    TypeTache,
)


def journee_date_de_la_tache(db: Session, tache: Tache) -> date:
    """Traverse tâche → trajet → mission → journée — ces liens ne sont que des colonnes `_id`
    sans relation ORM chargée automatiquement (voir `api/models.py`), d'où les trois `db.get`
    successifs plutôt qu'un accès par attribut."""
    trajet = db.get(Trajet, tache.trajet_id)
    assert trajet is not None
    mission = db.get(Mission, trajet.mission_id)
    assert mission is not None
    journee = db.get(Journee, mission.journee_id)
    assert journee is not None
    return journee.date


def mouvements_pendants(db: Session, entreprise_id: uuid.UUID) -> list[tuple[date, str, int]]:
    """`(date de journée, produit_id, delta)` pour chaque bloc actif référencé par une tâche de
    dépôt (delta négatif, le contenu quitte le stock) ou de récupération seule (delta positif,
    le contenu revient au stock) d'une mission encore active de l'entreprise courante (voir
    [phase 24](../docs/phase/phase-24-multi-tenant-fondations.md)). Même précédence
    DEPOT > RECUPERATION que `cloturer_mission` : un bloc référencé par les deux dans la même
    mission compte comme un dépôt (livré, terminal), jamais un aller-retour neutre.
    """
    missions = db.scalars(
        select(Mission).where(
            Mission.entreprise_id == entreprise_id,
            Mission.supprime_le.is_(None),
            Mission.statut.in_((StatutMission.PLANIFIEE, StatutMission.EN_COURS)),
        )
    ).all()

    mouvements: list[tuple[date, str, int]] = []
    for mission in missions:
        journee = db.get(Journee, mission.journee_id)
        assert journee is not None
        par_type = blocs_par_type_tache_de_la_mission(db, mission.id)
        for bloc_id, types in par_type.items():
            if TypeTache.DEPOT not in types and TypeTache.RECUPERATION not in types:
                continue
            bloc = db.get(BlocORM, bloc_id)
            if bloc is None or not bloc.composition:
                continue
            signe = -1 if TypeTache.DEPOT in types else 1
            for ligne in lignes_depuis_composition(bloc.composition):
                mouvements.append((journee.date, ligne.produit_id, signe * ligne.quantite))
    return mouvements


def solde_minimum_projete(
    db: Session, entreprise_id: uuid.UUID, produit_id: uuid.UUID, jusqua: date
) -> int:
    """Simule le solde chronologique d'un produit (`Produit.stock_total` puis les mouvements
    pendants triés par date, jusqu'à `jusqua` incluse) et renvoie le solde le plus bas atteint —
    pas seulement le solde final, pour détecter un déficit intermédiaire même si tout se
    rééquilibre ensuite. Les mouvements d'une même date sont sommés sans ordre garanti entre eux
    (résolution à la journée, pas à l'heure — simplification assumée, cohérente avec le reste du
    modèle Mission/Journée) : seul l'ordre entre journées différentes affecte le résultat.
    """
    produit = db.get(ProduitORM, produit_id)
    if produit is None:
        return 0
    mouvements = sorted(
        (jour, delta)
        for jour, p_id, delta in mouvements_pendants(db, entreprise_id)
        if p_id == str(produit_id) and jour <= jusqua
    )
    solde = produit.stock_total
    solde_min = solde
    for _, delta in mouvements:
        solde += delta
        solde_min = min(solde_min, solde)
    return solde_min


def avertissements_rupture_pour_tache(
    db: Session, entreprise_id: uuid.UUID, tache: Tache
) -> list[str]:
    """Avertissements non bloquants (voir décision actée en phase 18) pour une tâche de dépôt
    fraîchement rattachée à des blocs — un par produit dont le solde projeté jusqu'à la date de
    la journée de cette tâche deviendrait négatif. Ne fait rien pour les autres types de tâche :
    seul un dépôt fait sortir du stock, donc seul un dépôt peut créer une rupture.
    """
    if tache.type_tache != TypeTache.DEPOT:
        return []

    journee_date = journee_date_de_la_tache(db, tache)
    produits_ids: set[uuid.UUID] = set()
    for bloc in tache.blocs:
        for ligne in lignes_depuis_composition(bloc.composition):
            produits_ids.add(uuid.UUID(ligne.produit_id))

    avertissements: list[str] = []
    for produit_id in sorted(produits_ids):
        solde_min = solde_minimum_projete(db, entreprise_id, produit_id, journee_date)
        if solde_min < 0:
            produit = db.get(ProduitORM, produit_id)
            nom = produit.nom if produit is not None else str(produit_id)
            avertissements.append(
                f'Stock projeté insuffisant pour "{nom}" : le solde atteindrait {solde_min} '
                f"unité(s) autour du {journee_date.isoformat()}, compte tenu des dépôts/"
                "récupérations déjà planifiés sur d'autres missions — estimation indicative, à "
                "vérifier sur le terrain."
            )
    return avertissements
