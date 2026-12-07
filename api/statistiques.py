"""Agrégats comptables (voir
[phase 21](../docs/phase/phase-21-statistiques-comptables.md)) — valeur/poids transportés par
journée sur un intervalle, taux de remplissage moyen par camion. Dérivés des données déjà
persistées (missions/tâches/calculs), aucune nouvelle table : même philosophie que
`api/stock_produits.py` (agrégat informatif, jamais une nouvelle source de vérité).

Le taux de remplissage réutilise les étapes de rejeu déjà stockées dans les calculs rattachés à
une mission (voir [phase 11](../docs/phase/phase-11-rejeu-trajet.md)) — même source de données
que la jauge affichée côté Flutter (voir
[phase 22](../docs/phase/phase-22-remplissage-camion-visualise.md)), formule identique
(réimplémentée ici en Python, là-bas en Dart, faute d'un champ API partagé — voir la décision
actée en phase 22).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from api.engine_adapters import bloc_orm_vers_domaine, camion_orm_vers_domaine
from api.mission_taches import taches_actives_de_la_mission
from api.models import BlocORM, CalculORM, CamionORM, Journee, Mission, Tache
from api.valorisation import valeur_taches


@dataclass(frozen=True)
class StatistiquesJournee:
    date: date
    nb_missions: int
    valeur_totale_eur: float
    poids_total_kg: float


@dataclass(frozen=True)
class StatistiquesCamion:
    camion_id: uuid.UUID
    camion_nom: str
    nb_etapes: int
    taux_remplissage_poids_moyen: float
    taux_remplissage_volume_moyen: float


def _poids_taches(taches: list[Tache]) -> float:
    """Même déduplication que `api.valorisation.valeur_taches` — un bloc référencé par
    plusieurs tâches (ex. chargement puis dépôt) ne doit être compté qu'une fois."""
    blocs_vus: dict[uuid.UUID, BlocORM] = {}
    for tache in taches:
        for bloc in tache.blocs:
            if bloc.supprime_le is None:
                blocs_vus[bloc.id] = bloc
    return sum(float(bloc.poids_kg) for bloc in blocs_vus.values())


def statistiques_par_journee(
    db: Session, entreprise_id: uuid.UUID, debut: date, fin: date
) -> list[StatistiquesJournee]:
    journees = db.scalars(
        select(Journee)
        .where(
            Journee.entreprise_id == entreprise_id,
            Journee.supprime_le.is_(None),
            Journee.date >= debut,
            Journee.date <= fin,
        )
        .order_by(Journee.date)
    ).all()

    resultat: list[StatistiquesJournee] = []
    for journee in journees:
        missions = list(
            db.scalars(
                select(Mission).where(
                    Mission.journee_id == journee.id, Mission.supprime_le.is_(None)
                )
            )
        )
        valeur = 0.0
        poids = 0.0
        for mission in missions:
            taches = taches_actives_de_la_mission(db, mission.id)
            valeur += valeur_taches(db, taches)
            poids += _poids_taches(taches)
        resultat.append(
            StatistiquesJournee(
                date=journee.date,
                nb_missions=len(missions),
                valeur_totale_eur=valeur,
                poids_total_kg=poids,
            )
        )
    return resultat


def statistiques_par_camion(
    db: Session, entreprise_id: uuid.UUID, debut: date, fin: date
) -> list[StatistiquesCamion]:
    calculs = db.scalars(
        select(CalculORM).where(
            CalculORM.entreprise_id == entreprise_id, CalculORM.mission_id.is_not(None)
        )
    ).all()

    ratios_poids: dict[uuid.UUID, list[float]] = {}
    ratios_volume: dict[uuid.UUID, list[float]] = {}
    for calcul in calculs:
        assert calcul.mission_id is not None
        mission = db.get(Mission, calcul.mission_id)
        if mission is None:
            continue
        journee = db.get(Journee, mission.journee_id)
        if journee is None or not (debut <= journee.date <= fin):
            continue

        plans = calcul.resultat.get("plans", {})
        assert isinstance(plans, dict)
        for camion_id_str, plan in plans.items():
            assert isinstance(plan, dict)
            camion = db.get(CamionORM, uuid.UUID(camion_id_str))
            if camion is None:
                continue
            camion_domaine = camion_orm_vers_domaine(camion)
            assert camion_domaine.volume_utile_m3 is not None

            etapes = plan.get("etapes", [])
            assert isinstance(etapes, list)
            for etape in etapes:
                assert isinstance(etape, dict)
                bloc_ids = etape.get("blocs_a_bord", [])
                assert isinstance(bloc_ids, list)
                poids_a_bord = 0.0
                volume_a_bord = 0.0
                for bloc_id_str in bloc_ids:
                    bloc = db.get(BlocORM, uuid.UUID(bloc_id_str))
                    if bloc is None:
                        continue
                    bloc_domaine = bloc_orm_vers_domaine(bloc)
                    assert bloc_domaine.volume_m3 is not None
                    poids_a_bord += bloc_domaine.poids_kg
                    volume_a_bord += bloc_domaine.volume_m3
                ratios_poids.setdefault(camion.id, []).append(
                    poids_a_bord / camion_domaine.poids_max_kg
                )
                ratios_volume.setdefault(camion.id, []).append(
                    volume_a_bord / camion_domaine.volume_utile_m3
                )

    resultat: list[StatistiquesCamion] = []
    for camion_id, poids_liste in ratios_poids.items():
        camion = db.get(CamionORM, camion_id)
        assert camion is not None
        volume_liste = ratios_volume.get(camion_id, [])
        resultat.append(
            StatistiquesCamion(
                camion_id=camion_id,
                camion_nom=camion.nom,
                nb_etapes=len(poids_liste),
                taux_remplissage_poids_moyen=sum(poids_liste) / len(poids_liste),
                taux_remplissage_volume_moyen=(
                    sum(volume_liste) / len(volume_liste) if volume_liste else 0.0
                ),
            )
        )
    resultat.sort(key=lambda s: s.camion_nom)
    return resultat
