"""Endpoint d'agrégats comptables (voir
[phase 21](../docs/phase/phase-21-statistiques-comptables.md)) — réservé au responsable
logistique, comme les autres vues d'ensemble sensibles (lancement de calcul, gestion du logo).
"""

from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from api.database import get_db
from api.models import RoleUtilisateur
from api.schemas import StatistiqueCamion, StatistiqueJournee, StatistiquesComptables
from api.security import exiger_role
from api.statistiques import statistiques_par_camion, statistiques_par_journee
from api.tenant import entreprise_id_courante

router = APIRouter(prefix="/statistiques", tags=["statistiques"])

_peut_consulter = exiger_role(RoleUtilisateur.RESPONSABLE_LOGISTIQUE)


@router.get("/comptabilite", response_model=StatistiquesComptables)
def comptabilite(
    debut: date,
    fin: date,
    db: Session = Depends(get_db),
    entreprise_id: uuid.UUID = Depends(entreprise_id_courante),
    _utilisateur: object = Depends(_peut_consulter),
) -> StatistiquesComptables:
    return StatistiquesComptables(
        par_journee=[
            StatistiqueJournee(
                date=s.date,
                nb_missions=s.nb_missions,
                valeur_totale_eur=s.valeur_totale_eur,
                poids_total_kg=s.poids_total_kg,
            )
            for s in statistiques_par_journee(db, entreprise_id, debut, fin)
        ],
        par_camion=[
            StatistiqueCamion(
                camion_id=s.camion_id,
                camion_nom=s.camion_nom,
                nb_etapes=s.nb_etapes,
                taux_remplissage_poids_moyen=s.taux_remplissage_poids_moyen,
                taux_remplissage_volume_moyen=s.taux_remplissage_volume_moyen,
            )
            for s in statistiques_par_camion(db, entreprise_id, debut, fin)
        ],
    )
