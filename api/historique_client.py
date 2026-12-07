"""Agrégats de l'historique et de la valeur d'un client (voir
[phase 29](../docs/phase/phase-29-historique-valeur-client.md)) — dérivés des missions/tâches
déjà persistées via les Lieux du client, aucune nouvelle table de faits : même philosophie que
`api/statistiques.py` (agrégat informatif, jamais une nouvelle source de vérité).

Le découpage "6 derniers mois / 6 mois précédents" utilise `Journee.date` (la date de la
mission), pas `Tache.debute_le`/`termine_le` : ces derniers restent nullables et souvent vides
sur l'historique existant (renseignés par l'app terrain uniquement à partir de la phase 29),
alors que `Journee.date` couvre toutes les missions passées. 182 jours est une approximation
volontaire de "6 mois" (pas de dépendance à un calendrier mois civil) — suffisant pour une
tendance informative, jamais un calcul comptable exact.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from api.marge import cout_taches
from api.models import Arret, Employe, Journee, LieuORM, Mission, Tache, Trajet, TypeTache
from api.valorisation import valeur_taches

_DUREE_FENETRE = timedelta(days=182)


@dataclass(frozen=True)
class EmployeRencontre:
    employe_id: uuid.UUID
    employe_nom: str
    nb_taches: int


@dataclass(frozen=True)
class HistoriqueClient:
    valeur_totale_eur: float
    nb_livraisons: int
    valeur_six_derniers_mois_eur: float
    valeur_six_mois_precedents_eur: float
    employes_rencontres: list[EmployeRencontre]
    # Marge dérivée (voir [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md)) —
    # coût camion/main d'œuvre des seules tâches de ce client, sans frais divers de trajet
    # (non attribuables à un client précis quand un trajet dessert plusieurs clients).
    marge_totale_eur: float


def _taches_livraison_du_client(
    db: Session, entreprise_id: uuid.UUID, client_id: uuid.UUID
) -> list[tuple[Tache, date]]:
    """Chaque tâche de dépôt/récupération active à un arrêt actif rattaché à un Lieu actif du
    client, avec la date de la journée de sa mission (mission/trajet actifs). Une tâche sans
    lieu formel (texte libre, voir phase 28) n'apparaît jamais ici — cohérent avec le fait que
    l'historique du client ne peut porter que sur ce qui lui est formellement rattaché.
    """
    resultat = db.execute(
        select(Tache, Journee.date)
        .join(Arret, Tache.arret_id == Arret.id)
        .join(LieuORM, Arret.lieu_id == LieuORM.id)
        .join(Trajet, Tache.trajet_id == Trajet.id)
        .join(Mission, Trajet.mission_id == Mission.id)
        .join(Journee, Mission.journee_id == Journee.id)
        .where(
            Tache.entreprise_id == entreprise_id,
            Tache.supprime_le.is_(None),
            Tache.type_tache.in_((TypeTache.DEPOT, TypeTache.RECUPERATION)),
            Arret.supprime_le.is_(None),
            LieuORM.client_id == client_id,
            LieuORM.supprime_le.is_(None),
            Trajet.supprime_le.is_(None),
            Mission.supprime_le.is_(None),
        )
    ).all()
    return [(tache, journee_date) for tache, journee_date in resultat]


def _employes_rencontres(db: Session, taches: list[Tache]) -> list[EmployeRencontre]:
    frequence: dict[uuid.UUID, int] = {}
    for tache in taches:
        if tache.execute_par_id is not None:
            frequence[tache.execute_par_id] = frequence.get(tache.execute_par_id, 0) + 1

    resultat: list[EmployeRencontre] = []
    for employe_id, nb_taches in frequence.items():
        employe = db.get(Employe, employe_id)
        if employe is not None:
            resultat.append(
                EmployeRencontre(
                    employe_id=employe_id, employe_nom=employe.nom, nb_taches=nb_taches
                )
            )
    resultat.sort(key=lambda e: e.nb_taches, reverse=True)
    return resultat


def historique_client(
    db: Session, entreprise_id: uuid.UUID, client_id: uuid.UUID
) -> HistoriqueClient:
    lignes = _taches_livraison_du_client(db, entreprise_id, client_id)
    taches = [tache for tache, _ in lignes]

    aujourdhui = date.today()
    debut_periode_recente = aujourdhui - _DUREE_FENETRE
    debut_periode_precedente = debut_periode_recente - _DUREE_FENETRE

    taches_recentes = [
        tache for tache, journee_date in lignes if journee_date >= debut_periode_recente
    ]
    taches_precedentes = [
        tache
        for tache, journee_date in lignes
        if debut_periode_precedente <= journee_date < debut_periode_recente
    ]

    return HistoriqueClient(
        valeur_totale_eur=valeur_taches(db, taches),
        nb_livraisons=len(taches),
        valeur_six_derniers_mois_eur=valeur_taches(db, taches_recentes),
        valeur_six_mois_precedents_eur=valeur_taches(db, taches_precedentes),
        employes_rencontres=_employes_rencontres(db, taches),
        marge_totale_eur=valeur_taches(db, taches) - cout_taches(db, taches),
    )
