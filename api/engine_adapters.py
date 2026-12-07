"""Pont entre les modèles ORM (persistance) et le moteur de calcul pur (`engine/`, phases 1-4).

Orchestre affectation ([phase 2](../docs/phase/phase-2-moteur-affectation.md)) + placement
([phase 3](../docs/phase/phase-3-moteur-placement.md)) + coloration/rendu
([phase 4](../docs/phase/phase-4-visualisation.md)) pour produire le résultat JSON d'un calcul.
Aucune logique métier ici au-delà de la conversion de type et de l'orchestration : les
contraintes dures/souples restent entièrement dans `engine/`, conformément à
development-rules.md ("aucune logique métier dans les couches API/UI").
"""

from __future__ import annotations

from api.mission_taches import EtapeChargement
from api.models import BlocORM, CamionORM, StatutCalcul
from engine.assignment import affecter_blocs
from engine.models import Bloc, Camion, Essieu
from engine.placement import PlanPlacement, PositionBloc, placer_blocs
from engine.rendering import (
    assigner_couleurs,
    expliquer_positions,
    formater_alertes,
    sequence_chargement,
)


def camion_orm_vers_domaine(camion: CamionORM) -> Camion:
    return Camion(
        id=str(camion.id),
        longueur_int_cm=float(camion.longueur_int_cm),
        largeur_int_cm=float(camion.largeur_int_cm),
        hauteur_int_cm=float(camion.hauteur_int_cm),
        largeur_porte_cm=float(camion.largeur_porte_cm),
        hauteur_porte_cm=float(camion.hauteur_porte_cm),
        poids_max_kg=float(camion.poids_max_kg),
        contraintes=tuple(camion.contraintes),
        contraintes_essieux=tuple(camion.contraintes_essieux),
        essieux=tuple(
            Essieu(position_cm=e["position_cm"], charge_max_kg=e["charge_max_kg"])
            for e in camion.essieux
        ),
        volume_utile_m3=(
            float(camion.volume_utile_m3) if camion.volume_utile_m3 is not None else None
        ),
    )


def bloc_orm_vers_domaine(bloc: BlocORM) -> Bloc:
    return Bloc(
        id=str(bloc.id),
        type_mobilite=bloc.type_mobilite,
        longueur_cm=float(bloc.longueur_cm),
        largeur_cm=float(bloc.largeur_cm),
        hauteur_cm=float(bloc.hauteur_cm),
        poids_kg=float(bloc.poids_kg),
        destination=bloc.destination,
        orientation_autorisee=bloc.orientation_autorisee,
        empilable=bloc.empilable,
        fixation_contenu=bloc.fixation_contenu,
        charge_max_supportee_kg=(
            float(bloc.charge_max_supportee_kg)
            if bloc.charge_max_supportee_kg is not None
            else None
        ),
        contraintes=tuple(bloc.contraintes),
        volume_m3=float(bloc.volume_m3) if bloc.volume_m3 is not None else None,
    )


def construire_resultat_calcul(
    camions: list[CamionORM],
    blocs: list[BlocORM],
    ordre_destinations: list[str] | None,
    marge_cm: float,
    marge_volume_ratio: float,
    sequence_retrait: list[frozenset[str]] | None = None,
    etapes: list[EtapeChargement] | None = None,
) -> tuple[StatutCalcul, dict[str, object]]:
    """`sequence_retrait`/`etapes` ne sont fournis que pour un calcul dérivé d'une mission
    (voir [phase 11](../docs/phase/phase-11-rejeu-trajet.md)) — `None` pour un calcul ad hoc,
    qui garde l'affichage statique existant (`etapes: []` dans le résultat).
    """
    camions_domaine = [camion_orm_vers_domaine(c) for c in camions]
    blocs_domaine = [bloc_orm_vers_domaine(b) for b in blocs]
    camions_par_id = {c.id: c for c in camions_domaine}
    blocs_par_id = {b.id: b for b in blocs_domaine}

    resultat_affectation = affecter_blocs(
        blocs_domaine, camions_domaine, marge_cm=marge_cm, marge_volume_ratio=marge_volume_ratio
    )

    plans: dict[str, object] = {}
    tous_faisables = resultat_affectation.faisable

    for camion_id in resultat_affectation.camions_utilises:
        blocs_du_camion = [
            blocs_par_id[bloc_id]
            for bloc_id, cid in resultat_affectation.affectation.items()
            if cid == camion_id
        ]
        plan = placer_blocs(
            blocs_du_camion,
            camions_par_id[camion_id],
            ordre_destinations=ordre_destinations,
            sequence_retrait=sequence_retrait,
            marge_cm=marge_cm,
            marge_volume_ratio=marge_volume_ratio,
        )
        couleurs = assigner_couleurs(plan.positions)
        tous_faisables = tous_faisables and plan.faisable

        plans[camion_id] = {
            "faisable": plan.faisable,
            "positions": {
                bloc_id: {
                    "x_cm": pos.x_cm,
                    "y_cm": pos.y_cm,
                    "z_cm": pos.z_cm,
                    "longueur_cm": pos.longueur_cm,
                    "largeur_cm": pos.largeur_cm,
                    "hauteur_cm": pos.hauteur_cm,
                }
                for bloc_id, pos in plan.positions.items()
            },
            "ordre_chargement": list(plan.ordre_chargement),
            "sequence_chargement": sequence_chargement(plan),
            "couleurs": couleurs,
            "alertes": formater_alertes([], plan.alertes),
            # Informatif uniquement (voir phases 9/11) — n'affecte jamais `faisable`/`statut`.
            "avertissements": [av.message for av in plan.avertissements],
            "explications": expliquer_positions(
                blocs_du_camion, camions_par_id[camion_id], plan, sequence_retrait
            ),
            "etapes": [
                {
                    "libelle": etape.libelle,
                    "arret_id": (str(etape.arret_id) if etape.arret_id is not None else None),
                    "blocs_a_bord": sorted(
                        str(bloc_id)
                        for bloc_id in etape.blocs_a_bord
                        if str(bloc_id) in plan.positions
                    ),
                }
                for etape in (etapes or [])
            ],
        }

    resultat: dict[str, object] = {
        "affectation": dict(resultat_affectation.affectation),
        "blocs_non_affectes": list(resultat_affectation.blocs_non_affectes),
        "camions_utilises": sorted(resultat_affectation.camions_utilises),
        "alertes_affectation": formater_alertes(resultat_affectation.alertes, []),
        "plans": plans,
    }

    statut = StatutCalcul.SUCCES if tous_faisables else StatutCalcul.ECHEC
    return statut, resultat


def plan_depuis_resultat_stocke(donnees_plan: dict[str, object]) -> PlanPlacement:
    """Reconstruit un `PlanPlacement` à partir du JSON stocké pour un camion, pour pouvoir
    réutiliser `rendu_vue_dessus`/`rendu_vue_arriere` (voir
    [phase 4](../docs/phase/phase-4-visualisation.md)). Les alertes ne sont pas reconstruites
    (non utilisées par ces deux fonctions de rendu) — seules `positions` et `ordre_chargement`
    le sont.
    """
    positions_json = donnees_plan["positions"]
    assert isinstance(positions_json, dict)
    positions = {
        bloc_id: PositionBloc(
            x_cm=pos["x_cm"],
            y_cm=pos["y_cm"],
            z_cm=pos["z_cm"],
            longueur_cm=pos["longueur_cm"],
            largeur_cm=pos["largeur_cm"],
            hauteur_cm=pos["hauteur_cm"],
        )
        for bloc_id, pos in positions_json.items()
    }
    ordre_chargement = donnees_plan["ordre_chargement"]
    assert isinstance(ordre_chargement, list)
    return PlanPlacement(positions=positions, ordre_chargement=tuple(ordre_chargement), alertes=())
