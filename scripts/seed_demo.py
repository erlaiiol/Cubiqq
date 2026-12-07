"""Peuple la base pointée par `CUBIQQ_DATABASE_URL` avec un compte et des données de
démonstration (voir Makefile, cible `demo`, et [phase 10](../docs/phase/phase-10-demo-enrichie.md)).
Pensé pour une base fraîchement migrée et vide — ne vise pas l'idempotence au-delà d'un contrôle
simple sur l'email du compte démo, la base de démo étant recréée à chaque cycle
`make demo` / `make demo-down`.

Couvre tous les types d'objets du modèle (journées, employés, camions, blocs, missions, trajets,
arrêts, tâches, calcul), avec les trois statuts de mission représentés et des statuts de bloc
dérivés des mêmes règles que les endpoints réels (`api/routers/missions.py::demarrer_mission`/
`cloturer_mission`, voir [phase 7](../docs/phase/phase-7-cycle-vie-blocs.md)) plutôt que posés à
la main, pour ne jamais diverger silencieusement de ces règles.

Depuis la [phase 20](../docs/phase/phase-20-prix-produits-boites-valorisation.md)/
[phase 23](../docs/phase/phase-23-demo-android-enrichie.md) : un catalogue produits/boîtes avec
prix, une composition déclarée sur chaque bloc (pour que les fiches PDF/la valorisation aient un
contenu réel), un calendrier sur une semaine dense, une mission "camion bien plein" dédiée
(chargement proche de la capacité max puis alternance dépôt/récupération sur plusieurs arrêts,
pour illustrer la jauge de remplissage de la
[phase 22](../docs/phase/phase-22-remplissage-camion-visualise.md)), et le logo Cubiqq
(`docs/brand/`) configuré en en-tête des fiches PDF.

Une mission (`planifiee`, sans construction manuelle de trajet/arrêts/tâches) est générée via
`api.planification_mission.planifier_mission_automatiquement` — le même code que
`POST /missions/{id}/planifier` — pour que `make demo` illustre concrètement la planification
automatique (voir [phase 13](../docs/phase/phase-13-planification-automatique.md)).

Lit les identifiants du compte démo depuis l'environnement (`CUBIQQ_DEMO_EMAIL`,
`CUBIQQ_DEMO_MOT_DE_PASSE`) plutôt que de les figer ici, pour que le Makefile reste la seule
source de vérité sur ces valeurs (voir le bouton de connexion en un clic côté Flutter, qui
reçoit les mêmes identifiants via `--dart-define`).
"""

from __future__ import annotations

import os
import sys
import uuid
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import select, update  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from api.database import SessionLocal  # noqa: E402
from api.engine_adapters import construire_resultat_calcul  # noqa: E402
from api.mission_taches import (  # noqa: E402
    blocs_par_type_tache_de_la_mission,
    etapes_de_la_mission,
    sequence_retrait_de_la_mission,
    taches_actives_de_la_mission,
)
from api.models import (  # noqa: E402
    Arret,
    BlocORM,
    BoiteORM,
    BoiteProduitORM,
    CalculORM,
    CamionORM,
    Employe,
    EntrepriseORM,
    Journee,
    Mission,
    ProduitORM,
    RoleUtilisateur,
    StatutBloc,
    StatutMission,
    Tache,
    Trajet,
    TypeTache,
    Utilisateur,
)
from api.planification_mission import planifier_mission_automatiquement  # noqa: E402
from api.security import hacher_mot_de_passe  # noqa: E402
from engine.models import FixationContenu, TypeMobilite  # noqa: E402
from engine.validation import (  # noqa: E402
    MARGE_SECURITE_CM_DEFAUT,
    MARGE_SECURITE_VOLUME_RATIO_DEFAUT,
)

DEMO_EMAIL = os.environ.get("CUBIQQ_DEMO_EMAIL", "demo@cubiqq.app")
DEMO_MOT_DE_PASSE = os.environ.get("CUBIQQ_DEMO_MOT_DE_PASSE", "demo12345")

# Compte démo distinct, rôle EMPLOYE — volontairement figé ici (pas lu depuis l'environnement
# comme DEMO_EMAIL/DEMO_MOT_DE_PASSE ci-dessus) car seul `make demo-android`/
# `demo-android-tethered` s'y connecte (voir Makefile, DEMO_ANDROID_EMAIL/DEMO_ANDROID_PASSWORD,
# valeurs identiques ici par construction) pour refléter le périmètre restreint de l'app mobile
# depuis la [phase 37](../docs/phase/phase-37-recentrage-app-mobile-worker.md) — `make demo`/
# `dev-full` continuent d'utiliser le compte manager ci-dessus, inchangé.
DEMO_ANDROID_EMAIL = "demo.employe@cubiqq.app"
DEMO_ANDROID_MOT_DE_PASSE = "demo12345"

RACINE = Path(__file__).resolve().parent.parent


def _creer_entreprise_demo(db: Session) -> EntrepriseORM:
    """Voir [phase 24](../docs/phase/phase-24-multi-tenant-fondations.md) — une entreprise
    "Démo" explicite plutôt que la ligne singleton d'avant cette phase, cohérent avec le
    modèle multi-tenant : toutes les données créées par ce script sont désormais rattachées à
    cette entreprise.
    """
    existante = db.scalar(select(EntrepriseORM).where(EntrepriseORM.nom == "Démo"))
    if existante is not None:
        return existante
    entreprise = EntrepriseORM(nom="Démo", actif=True)
    db.add(entreprise)
    db.flush()
    return entreprise


def _creer_utilisateur_demo(db: Session, entreprise_id: uuid.UUID) -> Utilisateur:
    existant = db.scalar(select(Utilisateur).where(Utilisateur.email == DEMO_EMAIL))
    if existant is not None:
        return existant
    utilisateur = Utilisateur(
        email=DEMO_EMAIL,
        mot_de_passe_hache=hacher_mot_de_passe(DEMO_MOT_DE_PASSE),
        role=RoleUtilisateur.RESPONSABLE_LOGISTIQUE,
        entreprise_id=entreprise_id,
    )
    db.add(utilisateur)
    db.flush()
    return utilisateur


def _creer_utilisateur_demo_employe(db: Session, entreprise_id: uuid.UUID) -> Utilisateur:
    """Même principe que `_creer_utilisateur_demo` ci-dessus, additif — voir
    [phase 37](../docs/phase/phase-37-recentrage-app-mobile-worker.md).
    """
    existant = db.scalar(select(Utilisateur).where(Utilisateur.email == DEMO_ANDROID_EMAIL))
    if existant is not None:
        return existant
    utilisateur = Utilisateur(
        email=DEMO_ANDROID_EMAIL,
        mot_de_passe_hache=hacher_mot_de_passe(DEMO_ANDROID_MOT_DE_PASSE),
        role=RoleUtilisateur.EMPLOYE,
        entreprise_id=entreprise_id,
    )
    db.add(utilisateur)
    db.flush()
    return utilisateur


def _configurer_logo_entreprise(db: Session, entreprise: EntrepriseORM) -> None:
    """Voir [phase 23](../docs/phase/phase-23-demo-android-enrichie.md) — logo Cubiqq affiché
    en en-tête des fiches PDF, y compris en démo. Écriture directe via l'ORM (comme le reste de
    ce script) plutôt que par l'endpoint HTTP : pas de validation de signature d'octets à
    reproduire ici, cette base est de confiance.
    """
    chemin_logo = RACINE / "docs" / "brand" / "cubiqq-logo-horizontal.png"
    entreprise.logo = chemin_logo.read_bytes()
    entreprise.logo_type_mime = "image/png"
    db.flush()


def _creer_camions(db: Session, entreprise_id: uuid.UUID) -> list[CamionORM]:
    donnees = [
        dict(
            nom="CAMION-1 · Porteur 20T",
            longueur_int_cm=1000.0,
            largeur_int_cm=250.0,
            hauteur_int_cm=250.0,
            largeur_porte_cm=240.0,
            hauteur_porte_cm=240.0,
            poids_max_kg=10_000.0,
        ),
        dict(
            nom="CAMION-2 · Porteur 12T",
            longueur_int_cm=700.0,
            largeur_int_cm=230.0,
            hauteur_int_cm=230.0,
            largeur_porte_cm=220.0,
            hauteur_porte_cm=220.0,
            poids_max_kg=6_000.0,
        ),
        dict(
            nom="CAMION-3 · Semi-remorque",
            longueur_int_cm=1360.0,
            largeur_int_cm=245.0,
            hauteur_int_cm=270.0,
            largeur_porte_cm=240.0,
            hauteur_porte_cm=260.0,
            poids_max_kg=24_000.0,
        ),
        dict(
            nom="CAMION-4 · Fourgon 3.5T",
            longueur_int_cm=400.0,
            largeur_int_cm=200.0,
            hauteur_int_cm=200.0,
            largeur_porte_cm=190.0,
            hauteur_porte_cm=190.0,
            poids_max_kg=1_500.0,
        ),
    ]
    camions = [CamionORM(**d, entreprise_id=entreprise_id) for d in donnees]
    db.add_all(camions)
    db.flush()
    return camions


def _creer_catalogue(
    db: Session, entreprise_id: uuid.UUID
) -> tuple[dict[str, ProduitORM], dict[str, BoiteORM]]:
    """Catalogue produits/boîtes avec prix (voir
    [phase 20](../docs/phase/phase-20-prix-produits-boites-valorisation.md)) — sert à composer
    les blocs ci-dessous, pour que la valorisation et les fiches PDF aient un contenu réel en
    démo plutôt qu'un simple "(aucun produit renseigné)".
    """
    produits_donnees = [
        dict(
            nom="Verre à pied",
            poids_unitaire_kg=0.25,
            longueur_cm=8.0,
            largeur_cm=8.0,
            hauteur_cm=18.0,
            stock_total=500,
            prix_achat_unitaire_eur=2.1,
            prix_vente_unitaire_eur=3.5,
        ),
        dict(
            nom="Assiette plate",
            poids_unitaire_kg=0.6,
            longueur_cm=25.0,
            largeur_cm=25.0,
            hauteur_cm=3.0,
            stock_total=300,
            prix_achat_unitaire_eur=3.6,
            prix_vente_unitaire_eur=6.0,
        ),
        dict(
            nom="Carton de livres",
            poids_unitaire_kg=8.0,
            longueur_cm=40.0,
            largeur_cm=30.0,
            hauteur_cm=30.0,
            stock_total=200,
            prix_achat_unitaire_eur=9.0,
            prix_vente_unitaire_eur=15.0,
        ),
        dict(
            nom="Vêtement (housse)",
            poids_unitaire_kg=0.8,
            longueur_cm=60.0,
            largeur_cm=10.0,
            hauteur_cm=100.0,
            stock_total=150,
            prix_achat_unitaire_eur=2.4,
            prix_vente_unitaire_eur=4.0,
        ),
        dict(
            nom="Lampe de bureau",
            poids_unitaire_kg=1.5,
            longueur_cm=20.0,
            largeur_cm=20.0,
            hauteur_cm=40.0,
            stock_total=80,
            prix_achat_unitaire_eur=15.0,
            prix_vente_unitaire_eur=25.0,
        ),
        dict(
            nom="Chaise pliante",
            poids_unitaire_kg=4.0,
            longueur_cm=45.0,
            largeur_cm=45.0,
            hauteur_cm=90.0,
            stock_total=60,
            prix_achat_unitaire_eur=10.8,
            prix_vente_unitaire_eur=18.0,
        ),
        dict(
            nom="Carton vaisselle",
            poids_unitaire_kg=6.0,
            longueur_cm=35.0,
            largeur_cm=35.0,
            hauteur_cm=35.0,
            stock_total=180,
            prix_achat_unitaire_eur=7.2,
            prix_vente_unitaire_eur=12.0,
        ),
    ]
    produits = {
        str(d["nom"]): ProduitORM(**d, entreprise_id=entreprise_id) for d in produits_donnees
    }
    db.add_all(produits.values())
    db.flush()

    boites_donnees = [
        dict(
            nom="Carton standard",
            longueur_cm=40.0,
            largeur_cm=30.0,
            hauteur_cm=30.0,
            poids_kg=0.6,
            stock_total=100,
            prix_unitaire_eur=1.2,
        ),
        dict(
            nom="Carton renforcé",
            longueur_cm=50.0,
            largeur_cm=40.0,
            hauteur_cm=40.0,
            poids_kg=1.0,
            stock_total=60,
            prix_unitaire_eur=2.5,
        ),
        dict(
            nom="Housse chaise",
            longueur_cm=50.0,
            largeur_cm=50.0,
            hauteur_cm=10.0,
            poids_kg=0.3,
            stock_total=40,
            prix_unitaire_eur=3.0,
        ),
    ]
    boites = {
        str(d["nom"]): BoiteORM(**d, entreprise_id=entreprise_id) for d in boites_donnees
    }
    db.add_all(boites.values())
    db.flush()

    capacites = [
        BoiteProduitORM(
            boite_id=boites["Carton standard"].id,
            produit_id=produits["Verre à pied"].id,
            quantite_max=24,
        ),
        BoiteProduitORM(
            boite_id=boites["Carton standard"].id,
            produit_id=produits["Assiette plate"].id,
            quantite_max=12,
        ),
        BoiteProduitORM(
            boite_id=boites["Carton renforcé"].id,
            produit_id=produits["Lampe de bureau"].id,
            quantite_max=4,
        ),
        BoiteProduitORM(
            boite_id=boites["Carton renforcé"].id,
            produit_id=produits["Vêtement (housse)"].id,
            quantite_max=8,
        ),
        BoiteProduitORM(
            boite_id=boites["Housse chaise"].id,
            produit_id=produits["Vêtement (housse)"].id,
            quantite_max=1,
        ),
    ]
    db.add_all(capacites)
    db.flush()
    return produits, boites


def _composition(
    produits: dict[str, ProduitORM], *lignes: tuple[str, int]
) -> list[dict[str, object]]:
    """Ce script écrit directement en ORM (pas via `POST /blocs`) : le couple
    `prix_achat_unitaire_eur_au_moment`/`prix_vente_unitaire_eur_au_moment` (voir
    [phase 30](../docs/phase/phase-30-historisation-prix.md)/
    [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md)) doit donc être capturé ici
    à la main, exactement comme le ferait `api/routers/blocs.py::_composition_vers_jsonb` à
    l'écriture."""
    return [
        {
            "produit_id": str(produits[nom].id),
            "quantite": quantite,
            "prix_achat_unitaire_eur_au_moment": float(produits[nom].prix_achat_unitaire_eur),
            "prix_vente_unitaire_eur_au_moment": float(produits[nom].prix_vente_unitaire_eur),
        }
        for nom, quantite in lignes
    ]


def _creer_blocs(
    db: Session, entreprise_id: uuid.UUID, produits: dict[str, ProduitORM]
) -> list[BlocORM]:
    donnees = [
        dict(
            identifiant="BLOC-001",
            type_mobilite=TypeMobilite.PALETTE,
            longueur_cm=120.0,
            largeur_cm=80.0,
            hauteur_cm=100.0,
            poids_kg=82.0,
            destination="Lyon",
            orientation_autorisee=True,
            empilable=True,
            charge_max_supportee_kg=150.0,
            fixation_contenu=FixationContenu.FILME,
            composition=_composition(produits, ("Verre à pied", 24), ("Assiette plate", 12)),
        ),
        dict(
            identifiant="BLOC-002",
            type_mobilite=TypeMobilite.CHARIOT_4_ROUES,
            longueur_cm=140.0,
            largeur_cm=100.0,
            hauteur_cm=110.0,
            poids_kg=145.0,
            destination="Lyon",
            orientation_autorisee=True,
            empilable=False,
            fixation_contenu=FixationContenu.SANGLE,
            composition=_composition(produits, ("Carton vaisselle", 10), ("Lampe de bureau", 6)),
        ),
        dict(
            identifiant="BLOC-003",
            type_mobilite=TypeMobilite.PALETTE,
            longueur_cm=100.0,
            largeur_cm=100.0,
            hauteur_cm=90.0,
            poids_kg=60.0,
            destination="Marseille",
            orientation_autorisee=True,
            empilable=True,
            charge_max_supportee_kg=100.0,
            fixation_contenu=FixationContenu.STABLE_SANS_FIXATION,
            composition=_composition(produits, ("Assiette plate", 20)),
        ),
        dict(
            identifiant="BLOC-004",
            type_mobilite=TypeMobilite.CHARIOT_2_ROUES,
            longueur_cm=130.0,
            largeur_cm=90.0,
            hauteur_cm=120.0,
            poids_kg=98.0,
            destination="Marseille",
            orientation_autorisee=False,
            empilable=False,
            fixation_contenu=FixationContenu.SANGLE,
            composition=_composition(produits, ("Vêtement (housse)", 15), ("Chaise pliante", 4)),
        ),
        dict(
            identifiant="BLOC-005",
            type_mobilite=TypeMobilite.PORTE_MANUELLEMENT,
            longueur_cm=60.0,
            largeur_cm=60.0,
            hauteur_cm=140.0,
            poids_kg=35.0,
            destination="Marseille",
            orientation_autorisee=True,
            empilable=False,
            fixation_contenu=FixationContenu.FILME,
            composition=_composition(produits, ("Lampe de bureau", 10)),
        ),
        dict(
            identifiant="BLOC-006",
            type_mobilite=TypeMobilite.PALETTE,
            longueur_cm=110.0,
            largeur_cm=90.0,
            hauteur_cm=95.0,
            poids_kg=70.0,
            destination="Bordeaux",
            orientation_autorisee=True,
            empilable=True,
            charge_max_supportee_kg=120.0,
            fixation_contenu=FixationContenu.SANGLE,
            composition=_composition(produits, ("Verre à pied", 30), ("Vêtement (housse)", 10)),
        ),
        dict(
            identifiant="BLOC-007",
            type_mobilite=TypeMobilite.CHARIOT_4_ROUES,
            longueur_cm=150.0,
            largeur_cm=100.0,
            hauteur_cm=115.0,
            poids_kg=160.0,
            destination="Bordeaux",
            orientation_autorisee=True,
            empilable=False,
            fixation_contenu=FixationContenu.STABLE_SANS_FIXATION,
            composition=_composition(produits, ("Chaise pliante", 20), ("Carton de livres", 5)),
        ),
        dict(
            identifiant="BLOC-008",
            type_mobilite=TypeMobilite.CHARIOT_2_ROUES,
            longueur_cm=95.0,
            largeur_cm=75.0,
            hauteur_cm=100.0,
            poids_kg=54.0,
            destination="Bordeaux",
            orientation_autorisee=False,
            empilable=False,
            fixation_contenu=FixationContenu.FILME,
            composition=_composition(produits, ("Carton vaisselle", 4)),
        ),
        # BLOC-009/010 : dédiés à la mission planifiée automatiquement (voir
        # `_creer_mission_planifiee_automatiquement`) — destinations distinctes pour illustrer
        # la correspondance bloc → arrêt par le champ `destination`.
        dict(
            identifiant="BLOC-009",
            type_mobilite=TypeMobilite.PALETTE,
            longueur_cm=90.0,
            largeur_cm=90.0,
            hauteur_cm=90.0,
            poids_kg=40.0,
            destination="Toulouse",
            orientation_autorisee=True,
            empilable=True,
            charge_max_supportee_kg=80.0,
            fixation_contenu=FixationContenu.SANGLE,
            composition=_composition(produits, ("Verre à pied", 16)),
        ),
        dict(
            identifiant="BLOC-010",
            type_mobilite=TypeMobilite.PALETTE,
            longueur_cm=90.0,
            largeur_cm=90.0,
            hauteur_cm=90.0,
            poids_kg=45.0,
            destination="Nantes",
            orientation_autorisee=True,
            empilable=True,
            charge_max_supportee_kg=80.0,
            fixation_contenu=FixationContenu.SANGLE,
            composition=_composition(produits, ("Assiette plate", 15)),
        ),
    ]
    blocs = [BlocORM(**d, entreprise_id=entreprise_id) for d in donnees]
    db.add_all(blocs)
    db.flush()
    return blocs


def _creer_blocs_camion_complet(
    db: Session, entreprise_id: uuid.UUID, produits: dict[str, ProduitORM]
) -> list[BlocORM]:
    """Blocs dédiés à "Tournée Nice — camion complet" (voir
    `_creer_mission_camion_complet`) — poids choisis pour amener CAMION-4 (poids_max 1500 kg)
    proche de sa capacité au départ, puis dessiner une courbe de remplissage marquée au fil des
    arrêts (voir [phase 22](../docs/phase/phase-22-remplissage-camion-visualise.md))."""
    donnees = [
        dict(
            identifiant="BLOC-011",
            type_mobilite=TypeMobilite.CHARIOT_4_ROUES,
            longueur_cm=120.0,
            largeur_cm=100.0,
            hauteur_cm=100.0,
            poids_kg=280.0,
            destination="Nice",
            orientation_autorisee=True,
            empilable=False,
            fixation_contenu=FixationContenu.SANGLE,
            composition=_composition(produits, ("Chaise pliante", 28), ("Carton de livres", 9)),
        ),
        dict(
            identifiant="BLOC-012",
            type_mobilite=TypeMobilite.CHARIOT_4_ROUES,
            longueur_cm=110.0,
            largeur_cm=100.0,
            hauteur_cm=100.0,
            poids_kg=260.0,
            destination="Nice",
            orientation_autorisee=True,
            empilable=False,
            fixation_contenu=FixationContenu.SANGLE,
            composition=_composition(produits, ("Carton vaisselle", 18)),
        ),
        dict(
            identifiant="BLOC-013",
            type_mobilite=TypeMobilite.PALETTE,
            longueur_cm=100.0,
            largeur_cm=90.0,
            hauteur_cm=95.0,
            poids_kg=270.0,
            destination="Nice",
            orientation_autorisee=True,
            empilable=True,
            charge_max_supportee_kg=100.0,
            fixation_contenu=FixationContenu.FILME,
            composition=_composition(produits, ("Lampe de bureau", 36), ("Vêtement (housse)", 18)),
        ),
        dict(
            identifiant="BLOC-014",
            type_mobilite=TypeMobilite.PALETTE,
            longueur_cm=100.0,
            largeur_cm=90.0,
            hauteur_cm=90.0,
            poids_kg=230.0,
            destination="Nice",
            orientation_autorisee=True,
            empilable=True,
            charge_max_supportee_kg=100.0,
            fixation_contenu=FixationContenu.FILME,
            composition=_composition(produits, ("Verre à pied", 54), ("Assiette plate", 26)),
        ),
        dict(
            identifiant="BLOC-015",
            type_mobilite=TypeMobilite.CHARIOT_2_ROUES,
            longueur_cm=90.0,
            largeur_cm=80.0,
            hauteur_cm=90.0,
            poids_kg=210.0,
            destination="Nice",
            orientation_autorisee=False,
            empilable=False,
            fixation_contenu=FixationContenu.SANGLE,
            composition=_composition(produits, ("Carton de livres", 13)),
        ),
        # Récupéré en cours de route (voir la tâche RECUPERATION) — reste "à la maison" au
        # départ, jamais chargé avec les autres.
        dict(
            identifiant="BLOC-016",
            type_mobilite=TypeMobilite.CHARIOT_2_ROUES,
            longueur_cm=90.0,
            largeur_cm=80.0,
            hauteur_cm=90.0,
            poids_kg=180.0,
            destination="Nice",
            orientation_autorisee=False,
            empilable=False,
            fixation_contenu=FixationContenu.SANGLE,
            composition=_composition(produits, ("Vêtement (housse)", 22)),
        ),
    ]
    blocs = [BlocORM(**d, entreprise_id=entreprise_id) for d in donnees]
    db.add_all(blocs)
    db.flush()
    return blocs


def _creer_blocs_supplementaires(
    db: Session, entreprise_id: uuid.UUID, produits: dict[str, ProduitORM]
) -> list[BlocORM]:
    """Blocs dédiés aux missions supplémentaires du calendrier dense (voir
    `_creer_mission_toulouse_demain`/`_creer_mission_nantes_express`)."""
    donnees = [
        dict(
            identifiant="BLOC-017",
            type_mobilite=TypeMobilite.PALETTE,
            longueur_cm=100.0,
            largeur_cm=90.0,
            hauteur_cm=90.0,
            poids_kg=75.0,
            destination="Toulouse",
            orientation_autorisee=True,
            empilable=True,
            charge_max_supportee_kg=100.0,
            fixation_contenu=FixationContenu.SANGLE,
            composition=_composition(produits, ("Verre à pied", 20), ("Assiette plate", 10)),
        ),
        dict(
            identifiant="BLOC-018",
            type_mobilite=TypeMobilite.CHARIOT_4_ROUES,
            longueur_cm=120.0,
            largeur_cm=90.0,
            hauteur_cm=100.0,
            poids_kg=110.0,
            destination="Toulouse",
            orientation_autorisee=True,
            empilable=False,
            fixation_contenu=FixationContenu.FILME,
            composition=_composition(produits, ("Chaise pliante", 12)),
        ),
        dict(
            identifiant="BLOC-019",
            type_mobilite=TypeMobilite.PALETTE,
            longueur_cm=95.0,
            largeur_cm=85.0,
            hauteur_cm=90.0,
            poids_kg=65.0,
            destination="Nantes",
            orientation_autorisee=True,
            empilable=True,
            charge_max_supportee_kg=90.0,
            fixation_contenu=FixationContenu.SANGLE,
            composition=_composition(produits, ("Carton vaisselle", 8)),
        ),
        dict(
            identifiant="BLOC-020",
            type_mobilite=TypeMobilite.PORTE_MANUELLEMENT,
            longueur_cm=55.0,
            largeur_cm=55.0,
            hauteur_cm=120.0,
            poids_kg=32.0,
            destination="Nantes",
            orientation_autorisee=True,
            empilable=False,
            fixation_contenu=FixationContenu.FILME,
            composition=_composition(produits, ("Lampe de bureau", 12)),
        ),
    ]
    blocs = [BlocORM(**d, entreprise_id=entreprise_id) for d in donnees]
    db.add_all(blocs)
    db.flush()
    return blocs


def _creer_journees(db: Session, entreprise_id: uuid.UUID) -> dict[str, Journee]:
    """Une semaine dense (voir [phase 23](../docs/phase/phase-23-demo-android-enrichie.md)) —
    décalages en jours plutôt qu'un alignement sur les jours de semaine calendaires, pour ne
    jamais entrer en collision avec `aujourdhui` (contrainte d'unicité sur la date, voir
    `uq_journee_date`) quel que soit le jour d'exécution réel de `make demo`."""
    aujourdhui = date.today()
    journees = {
        "passee": Journee(date=aujourdhui - timedelta(days=5), entreprise_id=entreprise_id),
        "aujourdhui": Journee(date=aujourdhui, entreprise_id=entreprise_id),
        "demain": Journee(date=aujourdhui + timedelta(days=1), entreprise_id=entreprise_id),
        "j_plus_2": Journee(date=aujourdhui + timedelta(days=2), entreprise_id=entreprise_id),
        "j_plus_3": Journee(date=aujourdhui + timedelta(days=3), entreprise_id=entreprise_id),
        "future": Journee(date=aujourdhui + timedelta(days=4), entreprise_id=entreprise_id),
        "future_vide": Journee(
            date=aujourdhui + timedelta(days=10), entreprise_id=entreprise_id
        ),
    }
    db.add_all(journees.values())
    db.flush()
    return journees


def _creer_employes(db: Session, entreprise_id: uuid.UUID) -> list[Employe]:
    noms = ["Alice Martin", "Bruno Costa", "Chloé Nguyen", "David Cohen", "Emma Petit"]
    employes = [Employe(nom=nom, entreprise_id=entreprise_id) for nom in noms]
    db.add_all(employes)
    db.flush()
    return employes


def _creer_mission_planifiee(
    db: Session,
    entreprise_id: uuid.UUID,
    journee: Journee,
    employes: list[Employe],
    camion: CamionORM,
    blocs: list[BlocORM],
) -> Mission:
    """Livraison Lyon Sud — statut `planifiee` : aucune tâche n'a encore d'effet sur le statut
    des blocs (voir [phase 7](../docs/phase/phase-7-cycle-vie-blocs.md), les transitions ne se
    déclenchent qu'au démarrage/à la clôture d'une mission), les blocs restent `a_la_maison`.
    """
    mission = Mission(
        nom="Livraison Lyon Sud",
        journee_id=journee.id,
        statut=StatutMission.PLANIFIEE,
        employes=employes,
        entreprise_id=entreprise_id,
    )
    db.add(mission)
    db.flush()

    trajet = Trajet(mission_id=mission.id, nom="Lyon — aller", entreprise_id=entreprise_id)
    db.add(trajet)
    db.flush()

    arret = Arret(
        trajet_id=trajet.id, libelle="Client Lyon Sud", rang=0, entreprise_id=entreprise_id
    )
    db.add(arret)
    db.flush()

    db.add_all(
        [
            Tache(
                trajet_id=trajet.id,
                type_tache=TypeTache.CHARGEMENT,
                rang=0,
                camion_id=camion.id,
                blocs=blocs,
                entreprise_id=entreprise_id,
            ),
            Tache(
                trajet_id=trajet.id,
                type_tache=TypeTache.DEPOT,
                rang=1,
                camion_id=camion.id,
                arret_id=arret.id,
                blocs=blocs,
                entreprise_id=entreprise_id,
            ),
        ]
    )
    db.flush()
    return mission


def _demarrer_mission(db: Session, mission: Mission) -> None:
    """Reproduit l'effet de bord de `POST /missions/{id}/demarrer` sur les statuts de bloc (voir
    `api/routers/missions.py::demarrer_mission`) — appelle le même helper que l'endpoint réel
    plutôt que de recalculer la règle ici, pour ne jamais diverger de son comportement.
    """
    mission.statut = StatutMission.EN_COURS
    blocs_ids = set(blocs_par_type_tache_de_la_mission(db, mission.id).keys())
    if blocs_ids:
        db.execute(
            update(BlocORM).where(BlocORM.id.in_(blocs_ids)).values(statut=StatutBloc.EN_MISSION)
        )
    db.flush()


def _cloturer_mission(db: Session, mission: Mission) -> None:
    """Reproduit l'effet de bord de `POST /missions/{id}/cloturer` sur les statuts de bloc (voir
    `api/routers/missions.py::cloturer_mission`) — même remarque que `_demarrer_mission`.
    """
    mission.statut = StatutMission.TERMINEE
    par_type = blocs_par_type_tache_de_la_mission(db, mission.id)
    deposes = {bloc_id for bloc_id, types in par_type.items() if TypeTache.DEPOT in types}
    rentres = set(par_type.keys()) - deposes
    if deposes:
        db.execute(update(BlocORM).where(BlocORM.id.in_(deposes)).values(statut=StatutBloc.DEPOSE))
    if rentres:
        db.execute(
            update(BlocORM).where(BlocORM.id.in_(rentres)).values(statut=StatutBloc.A_LA_MAISON)
        )
    db.flush()


def _creer_mission_en_cours(
    db: Session,
    entreprise_id: uuid.UUID,
    journee: Journee,
    employes: list[Employe],
    camion: CamionORM,
    blocs: list[BlocORM],
) -> Mission:
    """Tournée Marseille — statut `en_cours` : la mission a été démarrée (voir
    `_demarrer_mission`), tous les blocs qu'elle référence passent donc `en_mission`.
    """
    bloc_003, bloc_004, bloc_005 = blocs

    mission = Mission(
        nom="Tournée Marseille",
        journee_id=journee.id,
        statut=StatutMission.PLANIFIEE,
        employes=employes,
        entreprise_id=entreprise_id,
    )
    db.add(mission)
    db.flush()

    trajet = Trajet(
        mission_id=mission.id, nom="Marseille — aller-retour", entreprise_id=entreprise_id
    )
    db.add(trajet)
    db.flush()

    arret = Arret(
        trajet_id=trajet.id,
        libelle="Client Marseille Nord",
        rang=0,
        entreprise_id=entreprise_id,
    )
    db.add(arret)
    db.flush()

    db.add_all(
        [
            Tache(
                trajet_id=trajet.id,
                type_tache=TypeTache.CHARGEMENT,
                rang=0,
                camion_id=camion.id,
                blocs=[bloc_003, bloc_004],
                entreprise_id=entreprise_id,
            ),
            Tache(
                trajet_id=trajet.id,
                type_tache=TypeTache.DEPOT,
                rang=1,
                camion_id=camion.id,
                arret_id=arret.id,
                blocs=[bloc_003],
                entreprise_id=entreprise_id,
            ),
            Tache(
                trajet_id=trajet.id,
                type_tache=TypeTache.RECUPERATION,
                rang=2,
                camion_id=camion.id,
                arret_id=arret.id,
                blocs=[bloc_005],
                entreprise_id=entreprise_id,
            ),
            Tache(
                trajet_id=trajet.id,
                type_tache=TypeTache.DECHARGEMENT,
                rang=3,
                camion_id=camion.id,
                blocs=[bloc_004, bloc_005],
                entreprise_id=entreprise_id,
            ),
        ]
    )
    db.flush()

    _demarrer_mission(db, mission)
    return mission


def _creer_mission_terminee(
    db: Session,
    entreprise_id: uuid.UUID,
    journee: Journee,
    employes: list[Employe],
    camion: CamionORM,
    blocs: list[BlocORM],
) -> Mission:
    """Tournée Bordeaux — statut `terminee`, sur deux trajets (aller/retour) pour montrer une
    mission à plusieurs trajets. BLOC-006 et BLOC-007 sont référencés par une tâche de dépôt et
    deviennent donc `depose` à la clôture (voir
    [phase 7](../docs/phase/phase-7-cycle-vie-blocs.md)). BLOC-008 (récupéré puis déchargé,
    jamais déposé) redevient `a_la_maison`.
    """
    bloc_006, bloc_007, bloc_008 = blocs

    mission = Mission(
        nom="Tournée Bordeaux",
        journee_id=journee.id,
        statut=StatutMission.PLANIFIEE,
        employes=employes,
        entreprise_id=entreprise_id,
    )
    db.add(mission)
    db.flush()

    trajet_aller = Trajet(
        mission_id=mission.id, nom="Bordeaux — aller", entreprise_id=entreprise_id
    )
    trajet_retour = Trajet(
        mission_id=mission.id, nom="Bordeaux — retour", entreprise_id=entreprise_id
    )
    db.add_all([trajet_aller, trajet_retour])
    db.flush()

    arret_client = Arret(
        trajet_id=trajet_aller.id,
        libelle="Client Bordeaux Centre",
        rang=0,
        entreprise_id=entreprise_id,
    )
    arret_entrepot = Arret(
        trajet_id=trajet_retour.id,
        libelle="Entrepôt Bordeaux",
        rang=0,
        entreprise_id=entreprise_id,
    )
    db.add_all([arret_client, arret_entrepot])
    db.flush()

    db.add_all(
        [
            Tache(
                trajet_id=trajet_aller.id,
                type_tache=TypeTache.CHARGEMENT,
                rang=0,
                camion_id=camion.id,
                blocs=[bloc_006, bloc_007],
                entreprise_id=entreprise_id,
            ),
            Tache(
                trajet_id=trajet_aller.id,
                type_tache=TypeTache.DEPOT,
                rang=1,
                camion_id=camion.id,
                arret_id=arret_client.id,
                blocs=[bloc_006, bloc_007],
                entreprise_id=entreprise_id,
            ),
            Tache(
                trajet_id=trajet_retour.id,
                type_tache=TypeTache.RECUPERATION,
                rang=0,
                camion_id=camion.id,
                arret_id=arret_entrepot.id,
                blocs=[bloc_008],
                entreprise_id=entreprise_id,
            ),
            Tache(
                trajet_id=trajet_retour.id,
                type_tache=TypeTache.DECHARGEMENT,
                rang=1,
                camion_id=camion.id,
                blocs=[bloc_008],
                entreprise_id=entreprise_id,
            ),
        ]
    )
    db.flush()

    _demarrer_mission(db, mission)
    _cloturer_mission(db, mission)
    return mission


def _creer_mission_planifiee_automatiquement(
    db: Session,
    entreprise_id: uuid.UUID,
    utilisateur: Utilisateur,
    journee: Journee,
    employes: list[Employe],
    camions_disponibles: list[CamionORM],
    blocs: list[BlocORM],
) -> Mission:
    """Tournée Toulouse-Nantes — statut `planifiee`, sans trajet/arrêts/tâches construits à la
    main : générés par `planifier_mission_automatiquement`, exactement comme
    `POST /missions/{id}/planifier` (voir
    [phase 13](../docs/phase/phase-13-planification-automatique.md)). Trois camions sont
    proposés (`camions_disponibles`) alors qu'un seul (le plus grand, voir
    `engine/assignment.py::affecter_blocs`) suffit à charger les deux blocs — illustre la
    minimisation du nombre de camions utilisés.
    """
    mission = Mission(
        nom="Tournée auto Toulouse-Nantes",
        journee_id=journee.id,
        statut=StatutMission.PLANIFIEE,
        employes=employes,
        entreprise_id=entreprise_id,
    )
    db.add(mission)
    db.flush()

    planifier_mission_automatiquement(
        db,
        entreprise_id,
        mission.id,
        [bloc.id for bloc in blocs],
        [camion.id for camion in camions_disponibles],
        ["Toulouse", "Nantes"],
        utilisateur,
    )
    return mission


def _creer_mission_camion_complet(
    db: Session,
    entreprise_id: uuid.UUID,
    journee: Journee,
    employes: list[Employe],
    camion: CamionORM,
    blocs: list[BlocORM],
) -> Mission:
    """Tournée Nice — camion complet : la démonstration phare du camion "bien plein" qui se vide
    et se remplit au fil du trajet (voir
    [phase 22](../docs/phase/phase-22-remplissage-camion-visualise.md)/
    [phase 23](../docs/phase/phase-23-demo-android-enrichie.md)). CAMION-4 (poids max 1500 kg)
    charge 5 blocs (1250 kg, 83 %) puis alterne dépôts/récupération sur 3 arrêts : départ 83 %
    -> après "Client Nice Port" 47 % -> après récupération à "Entrepôt Nice Ouest" 59 % ->
    après "Client Nice Est" 26 % -> déchargement final 0 %. Poids cumulé total (1430 kg) reste
    sous la capacité max (1500 kg) : le moteur ne calcule qu'un seul plan géométrique statique
    pour toute la mission (voir [phase 11](../docs/phase/phase-11-rejeu-trajet.md)), donc
    contraint par la somme de *tous* les blocs jamais présents à bord, pas seulement le pic
    simultané — un dépassement ici rendrait tout le calcul infaisable, pas seulement une étape.
    """
    bloc_011, bloc_012, bloc_013, bloc_014, bloc_015, bloc_016 = blocs

    mission = Mission(
        nom="Tournée Nice — camion complet",
        journee_id=journee.id,
        statut=StatutMission.PLANIFIEE,
        employes=employes,
        entreprise_id=entreprise_id,
    )
    db.add(mission)
    db.flush()

    trajet = Trajet(
        mission_id=mission.id, nom="Nice — tournée complète", entreprise_id=entreprise_id
    )
    db.add(trajet)
    db.flush()

    arret_port = Arret(
        trajet_id=trajet.id, libelle="Client Nice Port", rang=0, entreprise_id=entreprise_id
    )
    arret_entrepot = Arret(
        trajet_id=trajet.id,
        libelle="Entrepôt Nice Ouest",
        rang=1,
        entreprise_id=entreprise_id,
    )
    arret_est = Arret(
        trajet_id=trajet.id, libelle="Client Nice Est", rang=2, entreprise_id=entreprise_id
    )
    db.add_all([arret_port, arret_entrepot, arret_est])
    db.flush()

    db.add_all(
        [
            Tache(
                trajet_id=trajet.id,
                type_tache=TypeTache.CHARGEMENT,
                rang=0,
                camion_id=camion.id,
                blocs=[bloc_011, bloc_012, bloc_013, bloc_014, bloc_015],
                entreprise_id=entreprise_id,
            ),
            Tache(
                trajet_id=trajet.id,
                type_tache=TypeTache.DEPOT,
                rang=1,
                camion_id=camion.id,
                arret_id=arret_port.id,
                blocs=[bloc_011, bloc_012],
                entreprise_id=entreprise_id,
            ),
            Tache(
                trajet_id=trajet.id,
                type_tache=TypeTache.RECUPERATION,
                rang=2,
                camion_id=camion.id,
                arret_id=arret_entrepot.id,
                blocs=[bloc_016],
                entreprise_id=entreprise_id,
            ),
            Tache(
                trajet_id=trajet.id,
                type_tache=TypeTache.DEPOT,
                rang=3,
                camion_id=camion.id,
                arret_id=arret_est.id,
                blocs=[bloc_013, bloc_014],
                entreprise_id=entreprise_id,
            ),
            Tache(
                trajet_id=trajet.id,
                type_tache=TypeTache.DECHARGEMENT,
                rang=4,
                camion_id=camion.id,
                blocs=[bloc_015, bloc_016],
                entreprise_id=entreprise_id,
            ),
        ]
    )
    db.flush()

    _demarrer_mission(db, mission)
    return mission


def _creer_mission_toulouse_demain(
    db: Session,
    entreprise_id: uuid.UUID,
    journee: Journee,
    employes: list[Employe],
    camion: CamionORM,
    blocs: list[BlocORM],
) -> Mission:
    """Livraison Toulouse Nord — densifie le calendrier (voir
    [phase 23](../docs/phase/phase-23-demo-android-enrichie.md)) sur le jour suivant
    `aujourdhui`."""
    mission = Mission(
        nom="Livraison Toulouse Nord",
        journee_id=journee.id,
        statut=StatutMission.PLANIFIEE,
        employes=employes,
        entreprise_id=entreprise_id,
    )
    db.add(mission)
    db.flush()

    trajet = Trajet(mission_id=mission.id, nom="Toulouse — aller", entreprise_id=entreprise_id)
    db.add(trajet)
    db.flush()

    arret = Arret(
        trajet_id=trajet.id, libelle="Client Toulouse Nord", rang=0, entreprise_id=entreprise_id
    )
    db.add(arret)
    db.flush()

    db.add_all(
        [
            Tache(
                trajet_id=trajet.id,
                type_tache=TypeTache.CHARGEMENT,
                rang=0,
                camion_id=camion.id,
                blocs=blocs,
                entreprise_id=entreprise_id,
            ),
            Tache(
                trajet_id=trajet.id,
                type_tache=TypeTache.DEPOT,
                rang=1,
                camion_id=camion.id,
                arret_id=arret.id,
                blocs=blocs,
                entreprise_id=entreprise_id,
            ),
        ]
    )
    db.flush()
    return mission


def _creer_mission_nantes_express(
    db: Session,
    entreprise_id: uuid.UUID,
    journee: Journee,
    employes: list[Employe],
    camion: CamionORM,
    blocs: list[BlocORM],
) -> Mission:
    """Collecte Nantes Express — densifie le calendrier, statut `en_cours` (voir
    [phase 23](../docs/phase/phase-23-demo-android-enrichie.md))."""
    bloc_019, bloc_020 = blocs

    mission = Mission(
        nom="Collecte Nantes Express",
        journee_id=journee.id,
        statut=StatutMission.PLANIFIEE,
        employes=employes,
        entreprise_id=entreprise_id,
    )
    db.add(mission)
    db.flush()

    trajet = Trajet(mission_id=mission.id, nom="Nantes — collecte", entreprise_id=entreprise_id)
    db.add(trajet)
    db.flush()

    arret = Arret(
        trajet_id=trajet.id, libelle="Client Nantes Sud", rang=0, entreprise_id=entreprise_id
    )
    db.add(arret)
    db.flush()

    db.add_all(
        [
            Tache(
                trajet_id=trajet.id,
                type_tache=TypeTache.CHARGEMENT,
                rang=0,
                camion_id=camion.id,
                blocs=[bloc_019],
                entreprise_id=entreprise_id,
            ),
            Tache(
                trajet_id=trajet.id,
                type_tache=TypeTache.RECUPERATION,
                rang=1,
                camion_id=camion.id,
                arret_id=arret.id,
                blocs=[bloc_020],
                entreprise_id=entreprise_id,
            ),
            Tache(
                trajet_id=trajet.id,
                type_tache=TypeTache.DECHARGEMENT,
                rang=2,
                camion_id=camion.id,
                blocs=[bloc_019, bloc_020],
                entreprise_id=entreprise_id,
            ),
        ]
    )
    db.flush()

    _demarrer_mission(db, mission)
    return mission


def _creer_calcul_pour_mission(
    db: Session, entreprise_id: uuid.UUID, utilisateur: Utilisateur, mission: Mission
) -> None:
    """Un calcul rattaché à une mission (voir
    [phase 6](../docs/phase/phase-6-missions-trajets.md), dérivation flotte/blocs/ordre depuis
    une mission) — dérivation manuelle ici (même algorithme que
    `api/routers/calculs.py::_deriver_depuis_mission`) puisque ce script écrit directement via
    l'ORM plutôt que d'appeler l'API. Fournit aussi les étapes de rejeu (voir
    [phase 11](../docs/phase/phase-11-rejeu-trajet.md)), nécessaires à la jauge de remplissage
    (phase 22) et aux statistiques (phase 21) en démo.
    """
    camion_ids: set[uuid.UUID] = set()
    bloc_ids: set[uuid.UUID] = set()
    ordre_destinations: list[str] = []
    for tache in taches_actives_de_la_mission(db, mission.id):
        camion_ids.add(tache.camion_id)
        bloc_ids.update(bloc.id for bloc in tache.blocs if bloc.supprime_le is None)
        if tache.arret_id is not None:
            arret = db.get(Arret, tache.arret_id)
            assert arret is not None
            if not ordre_destinations or ordre_destinations[-1] != arret.libelle:
                ordre_destinations.append(arret.libelle)

    camions = list(db.scalars(select(CamionORM).where(CamionORM.id.in_(camion_ids))))
    blocs = list(db.scalars(select(BlocORM).where(BlocORM.id.in_(bloc_ids))))

    etapes = etapes_de_la_mission(db, mission.id)
    sequence_retrait = [
        frozenset(str(bloc_id) for bloc_id in groupe)
        for groupe in sequence_retrait_de_la_mission(etapes)
    ]

    statut, resultat = construire_resultat_calcul(
        camions,
        blocs,
        ordre_destinations=None,
        marge_cm=MARGE_SECURITE_CM_DEFAUT,
        marge_volume_ratio=MARGE_SECURITE_VOLUME_RATIO_DEFAUT,
        sequence_retrait=sequence_retrait,
        etapes=etapes,
    )

    calcul = CalculORM(
        entreprise_id=entreprise_id,
        lance_par_id=utilisateur.id,
        mission_id=mission.id,
        camion_ids=[str(c.id) for c in camions],
        bloc_ids=[str(b.id) for b in blocs],
        marge_cm=MARGE_SECURITE_CM_DEFAUT,
        marge_volume_ratio=MARGE_SECURITE_VOLUME_RATIO_DEFAUT,
        statut=statut,
        resultat=resultat,
    )
    db.add(calcul)
    db.flush()


def main() -> None:
    db = SessionLocal()
    try:
        entreprise = _creer_entreprise_demo(db)
        entreprise_id = entreprise.id
        utilisateur = _creer_utilisateur_demo(db, entreprise_id)
        _creer_utilisateur_demo_employe(db, entreprise_id)
        _configurer_logo_entreprise(db, entreprise)
        produits, boites = _creer_catalogue(db, entreprise_id)
        camions = _creer_camions(db, entreprise_id)
        blocs = _creer_blocs(db, entreprise_id, produits)
        blocs_camion_complet = _creer_blocs_camion_complet(db, entreprise_id, produits)
        blocs_supplementaires = _creer_blocs_supplementaires(db, entreprise_id, produits)
        journees = _creer_journees(db, entreprise_id)
        employes = _creer_employes(db, entreprise_id)
        db.commit()

        camion_1, camion_2, camion_3, camion_4 = camions
        (
            bloc_001,
            bloc_002,
            bloc_003,
            bloc_004,
            bloc_005,
            bloc_006,
            bloc_007,
            bloc_008,
            bloc_009,
            bloc_010,
        ) = blocs
        bloc_017, bloc_018, bloc_019, bloc_020 = blocs_supplementaires

        mission_planifiee = _creer_mission_planifiee(
            db,
            entreprise_id,
            journees["future"],
            [employes[0], employes[1]],
            camion_1,
            [bloc_001, bloc_002],
        )
        mission_en_cours = _creer_mission_en_cours(
            db,
            entreprise_id,
            journees["aujourdhui"],
            [employes[2], employes[3]],
            camion_2,
            [bloc_003, bloc_004, bloc_005],
        )
        mission_terminee = _creer_mission_terminee(
            db,
            entreprise_id,
            journees["passee"],
            [employes[4], employes[0]],
            camion_3,
            [bloc_006, bloc_007, bloc_008],
        )
        mission_camion_complet = _creer_mission_camion_complet(
            db,
            entreprise_id,
            journees["j_plus_2"],
            [employes[1], employes[3]],
            camion_4,
            blocs_camion_complet,
        )
        mission_toulouse_demain = _creer_mission_toulouse_demain(
            db,
            entreprise_id,
            journees["demain"],
            [employes[0], employes[2]],
            camion_1,
            [bloc_017, bloc_018],
        )
        mission_nantes_express = _creer_mission_nantes_express(
            db,
            entreprise_id,
            journees["j_plus_3"],
            [employes[4], employes[1]],
            camion_2,
            [bloc_019, bloc_020],
        )
        db.commit()

        _creer_calcul_pour_mission(db, entreprise_id, utilisateur, mission_en_cours)
        _creer_calcul_pour_mission(db, entreprise_id, utilisateur, mission_camion_complet)
        _creer_calcul_pour_mission(db, entreprise_id, utilisateur, mission_nantes_express)
        db.commit()

        mission_planifiee_auto = _creer_mission_planifiee_automatiquement(
            db,
            entreprise_id,
            utilisateur,
            journees["future"],
            [employes[2], employes[4]],
            [camion_1, camion_2, camion_4],
            [bloc_009, bloc_010],
        )
        db.commit()

        toutes_missions = [
            mission_planifiee,
            mission_en_cours,
            mission_terminee,
            mission_camion_complet,
            mission_toulouse_demain,
            mission_nantes_express,
            mission_planifiee_auto,
        ]
        print(f"Compte démo : {DEMO_EMAIL} / {DEMO_MOT_DE_PASSE}")
        print(
            f"{len(journees)} journée(s), {len(employes)} employé(s), {len(camions)} camion(s), "
            f"{len(blocs) + len(blocs_camion_complet) + len(blocs_supplementaires)} bloc(s), "
            f"{len(produits)} produit(s), {len(boites)} boîte(s)."
        )
        print(f"{len(toutes_missions)} mission(s) sur {len(journees)} journée(s) :")
        for m in toutes_missions:
            print(f"  - '{m.nom}' ({m.statut.value})")
        print("3 calculs rattachés à une mission, dont la démonstration 'camion complet'.")
        print("Logo d'entreprise configuré (docs/brand/cubiqq-logo-horizontal.png).")
    finally:
        db.close()


if __name__ == "__main__":
    main()
