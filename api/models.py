"""Modèles ORM SQLAlchemy — persistance PostgreSQL des camions/blocs (voir
[phase 1](../docs/phase/phase-1-modele-donnees.md)), des calculs de placement, et de
l'organisation opérationnelle journées/missions/trajets/tâches (voir
[phase 6](../docs/phase/phase-6-missions-trajets.md)).

Réutilise directement les enums du domaine (`TypeMobilite`, `FixationContenu`) plutôt que
de les dupliquer côté persistance — une seule source de vérité pour le vocabulaire métier.
Contraintes d'intégrité portées par la base (NOT NULL, FOREIGN KEY, CHECK) en plus de la
validation applicative, conformément à development-rules.md.
"""

from __future__ import annotations

import enum
import uuid
from datetime import date, datetime, time

from sqlalchemy import (
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    LargeBinary,
    Numeric,
    String,
    Table,
    Time,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from api.database import Base
from engine.models import FixationContenu, TypeMobilite


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)


class EntrepriseORM(Base):
    """Une entreprise cliente de la plateforme (voir
    [phase 24](../docs/phase/phase-24-multi-tenant-fondations.md)) — table multipliable
    depuis cette phase (elle était une ligne singleton fixe en
    [phase 19](../docs/phase/phase-19-fiches-pdf-logistiques.md)). Chaque entreprise isole ses
    propres données ; le logo reste un champ de cette table, désormais par tenant.
    """

    __tablename__ = "entreprises"

    id: Mapped[uuid.UUID] = _uuid_pk()
    nom: Mapped[str] = mapped_column(String(120), nullable=False)
    actif: Mapped[bool] = mapped_column(nullable=False, server_default="true")
    logo: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    logo_type_mime: Mapped[str | None] = mapped_column(String(50), nullable=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    modifie_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class RoleUtilisateur(enum.Enum):
    ADMIN = "admin"
    RESPONSABLE_LOGISTIQUE = "responsable_logistique"
    EMPLOYE = "employe"


class Utilisateur(Base):
    """Voir [phase 24](../docs/phase/phase-24-multi-tenant-fondations.md) — `ADMIN` opère la
    plateforme et n'est rattaché à aucune entreprise cliente (`entreprise_id` NULL) ;
    `RESPONSABLE_LOGISTIQUE`/`EMPLOYE` sont toujours rattachés à une entreprise. Contrainte
    portée par la base (pas seulement le code applicatif), conformément à
    development-rules.md.

    Les champs `libelle`/`provisionne_par_id`/`jeton_connexion_hache`/`expire_le`/
    `revoque_le` (voir [phase 26](../docs/phase/phase-26-comptes-equipe-multi-tenant.md))
    ne sont renseignés que pour un compte `EMPLOYE` provisionné à la volée par un manager ;
    `NULL` pour un compte créé par bootstrap/API admin.
    """

    __tablename__ = "utilisateurs"
    __table_args__ = (
        CheckConstraint(
            "(role = 'ADMIN' AND entreprise_id IS NULL) OR "
            "(role <> 'ADMIN' AND entreprise_id IS NOT NULL)",
            name="ck_utilisateur_entreprise_coherente_avec_role",
        ),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    mot_de_passe_hache: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[RoleUtilisateur] = mapped_column(default=RoleUtilisateur.EMPLOYE, nullable=False)
    entreprise_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("entreprises.id"), nullable=True, index=True
    )
    # NULL = pas de préférence personnalisée, le moteur applique ses valeurs par défaut
    # (voir engine/validation.py, MARGE_SECURITE_CM_DEFAUT/MARGE_SECURITE_VOLUME_RATIO_DEFAUT).
    marge_cm: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    marge_volume_ratio: Mapped[float | None] = mapped_column(Numeric(4, 3), nullable=True)
    libelle: Mapped[str | None] = mapped_column(String(120), nullable=True)
    provisionne_par_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("utilisateurs.id"), nullable=True
    )
    jeton_connexion_hache: Mapped[str | None] = mapped_column(String(255), nullable=True)
    expire_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoque_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class StatutCamion(enum.Enum):
    """Voir [phase 31](../docs/phase/phase-31-aptitude-disponibilite-ressources.md) — un
    camion `EN_MAINTENANCE`/`HORS_SERVICE` reste consultable (historique des missions
    passées) mais n'est plus proposé comme candidat à une nouvelle tâche/planification
    automatique. Jamais un blocage dur : une affectation malgré tout produit seulement un
    avertissement informatif (voir `api/ressources.py`).
    """

    EN_SERVICE = "en_service"
    EN_MAINTENANCE = "en_maintenance"
    HORS_SERVICE = "hors_service"


class CamionORM(Base):
    __tablename__ = "camions"
    __table_args__ = (
        CheckConstraint("longueur_int_cm > 0", name="ck_camion_longueur_positive"),
        CheckConstraint("largeur_int_cm > 0", name="ck_camion_largeur_positive"),
        CheckConstraint("hauteur_int_cm > 0", name="ck_camion_hauteur_positive"),
        CheckConstraint("poids_max_kg > 0", name="ck_camion_poids_max_positif"),
        CheckConstraint(
            "cout_par_km_eur IS NULL OR cout_par_km_eur >= 0",
            name="ck_camion_cout_par_km_non_negatif",
        ),
        CheckConstraint(
            "cout_fixe_journalier_eur IS NULL OR cout_fixe_journalier_eur >= 0",
            name="ck_camion_cout_fixe_journalier_non_negatif",
        ),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("entreprises.id"), nullable=False, index=True
    )
    nom: Mapped[str] = mapped_column(String(120), nullable=False)
    longueur_int_cm: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)
    largeur_int_cm: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)
    hauteur_int_cm: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)
    largeur_porte_cm: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)
    hauteur_porte_cm: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)
    poids_max_kg: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    # Statut opérationnel (voir
    # [phase 31](../docs/phase/phase-31-aptitude-disponibilite-ressources.md)) — n'affecte
    # jamais le moteur de placement (`engine.models.Camion` n'a pas ce champ), seulement le
    # filtrage des listes de candidats côté API/client et les avertissements d'affectation.
    statut: Mapped[StatutCamion] = mapped_column(default=StatutCamion.EN_SERVICE, nullable=False)
    contraintes: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    # Notes libres non structurées (jamais lues par le moteur) — à ne pas confondre avec
    # `essieux` ci-dessous, structuré et exploité par `engine.placement` (voir phase 9).
    contraintes_essieux: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    # list[{"position_cm": float, "charge_max_kg": float}] — voir engine.models.Essieu. Jamais
    # une contrainte bloquante, seulement une préférence d'optimisation et un avertissement
    # informatif (voir phase 9).
    essieux: Mapped[list[dict[str, float]]] = mapped_column(JSONB, default=list, nullable=False)
    volume_utile_m3: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    # Coûts d'exploitation courants (voir
    # [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md)) — variable (carburant/
    # usure, au km) et fixe (amortissement/leasing/assurance, indépendant du kilométrage),
    # nullables et cumulables : un coût réel combine souvent les deux. Jamais lus en direct par
    # le calcul de marge (`api/marge.py`), seulement au moment où `Tache.debute_le` est
    # renseigné (voir `api/routers/taches.py`) — même principe que le prix figé (phase 30).
    cout_par_km_eur: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    cout_fixe_journalier_eur: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    modifie_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    blocs: Mapped[list[BlocORM]] = relationship(back_populates="camion")


class StatutBloc(enum.Enum):
    """Voir [phase 7](../docs/phase/phase-7-cycle-vie-blocs.md). Transitions pilotées
    uniquement par le démarrage/la clôture d'une mission (jamais par l'employé bloc par
    bloc) : au démarrage, tout bloc référencé par une tâche de la mission passe `EN_MISSION` ;
    à la clôture, il passe `DEPOSE` s'il a été référencé par au moins une tâche de dépôt,
    sinon `A_LA_MAISON`.
    """

    A_LA_MAISON = "a_la_maison"
    EN_MISSION = "en_mission"
    DEPOSE = "depose"


class BlocORM(Base):
    __tablename__ = "blocs"
    __table_args__ = (
        CheckConstraint("longueur_cm > 0", name="ck_bloc_longueur_positive"),
        CheckConstraint("largeur_cm > 0", name="ck_bloc_largeur_positive"),
        CheckConstraint("hauteur_cm > 0", name="ck_bloc_hauteur_positive"),
        CheckConstraint("poids_kg >= 0", name="ck_bloc_poids_non_negatif"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("entreprises.id"), nullable=False, index=True
    )
    identifiant: Mapped[str] = mapped_column(String(120), nullable=False)
    type_mobilite: Mapped[TypeMobilite] = mapped_column(nullable=False)
    longueur_cm: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)
    largeur_cm: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)
    hauteur_cm: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)
    poids_kg: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    destination: Mapped[str] = mapped_column(String(120), nullable=False)
    # Rattachement optionnel à un Lieu formel (voir
    # [phase 28](../docs/phase/phase-28-clients-contraintes-trajet.md)) — `destination`
    # ci-dessus reste utilisable en secours tant qu'aucun Lieu n'a été créé pour cet
    # emplacement, aucune rupture du flux de saisie rapide existant. SET NULL (pas RESTRICT) :
    # un Lieu jamais physiquement supprimé via l'API à ce jour (soft-delete uniquement), ce
    # choix protège contre une future purge.
    lieu_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("lieux.id", ondelete="SET NULL"), nullable=True
    )
    orientation_autorisee: Mapped[bool] = mapped_column(nullable=False)
    empilable: Mapped[bool] = mapped_column(nullable=False)
    charge_max_supportee_kg: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    fixation_contenu: Mapped[FixationContenu] = mapped_column(nullable=False)
    contraintes: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    volume_m3: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    # list[{"produit_id": str, "quantite": int, "prix_achat_unitaire_eur_au_moment": float,
    # "prix_vente_unitaire_eur_au_moment": float}] — composition déclarative du bloc (voir
    # [phase 17](../docs/phase/phase-17-produits-et-boites.md)), utilisée pour deviner
    # longueur_cm/largeur_cm/hauteur_cm/poids_kg ci-dessus (voir engine/composition.py) mais
    # jamais lue champ par champ en SQL — même précédent que `CamionORM.essieux` ci-dessous.
    # Le couple prix achat/vente est figé côté serveur à l'écriture (voir
    # [phase 30](../docs/phase/phase-30-historisation-prix.md)/
    # [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md)) — jamais recalculé depuis
    # le catalogue courant, voir `api/valorisation.py`.
    composition: Mapped[list[dict[str, object]]] = mapped_column(
        JSONB, default=list, nullable=False
    )
    camion_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("camions.id", ondelete="SET NULL"), nullable=True
    )
    statut: Mapped[StatutBloc] = mapped_column(default=StatutBloc.A_LA_MAISON, nullable=False)
    # NULL = actif ; une date = à la corbeille depuis cet instant (même mécanisme que les
    # entités de la phase 6, voir api/corbeille.py) — jamais de suppression physique via l'API.
    supprime_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    modifie_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    camion: Mapped[CamionORM | None] = relationship(back_populates="blocs")


class ProduitORM(Base):
    """Un produit du catalogue réutilisable (voir
    [phase 17](../docs/phase/phase-17-produits-et-boites.md)) : taille/poids unitaires (ex. 1
    verre), toujours renseignés indépendamment de tout conditionnement en boîte.
    """

    __tablename__ = "produits"
    __table_args__ = (
        CheckConstraint("poids_unitaire_kg >= 0", name="ck_produit_poids_non_negatif"),
        CheckConstraint("longueur_cm > 0", name="ck_produit_longueur_positive"),
        CheckConstraint("largeur_cm > 0", name="ck_produit_largeur_positive"),
        CheckConstraint("hauteur_cm > 0", name="ck_produit_hauteur_positive"),
        CheckConstraint("stock_total >= 0", name="ck_produit_stock_total_non_negatif"),
        CheckConstraint("prix_achat_unitaire_eur >= 0", name="ck_produit_prix_achat_non_negatif"),
        CheckConstraint("prix_vente_unitaire_eur >= 0", name="ck_produit_prix_vente_non_negatif"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("entreprises.id"), nullable=False, index=True
    )
    nom: Mapped[str] = mapped_column(String(120), nullable=False)
    poids_unitaire_kg: Mapped[float] = mapped_column(Numeric(10, 3), nullable=False)
    longueur_cm: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)
    largeur_cm: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)
    hauteur_cm: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)
    # Quantité actuellement possédée "à la maison" — vérité à l'instant présent, ajustée
    # automatiquement à la clôture d'une mission (voir
    # [phase 18](../docs/phase/phase-18-disponibilite-stock-produit.md)), pas un simple champ
    # informatif statique.
    stock_total: Mapped[int] = mapped_column(nullable=False)
    # Prix d'achat et de vente unitaires, distincts depuis
    # [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md) (un seul champ avant —
    # `prix_unitaire_eur` — ne permettait aucune marge commerciale). `prix_vente_unitaire_eur`
    # sert à valoriser la composition d'un bloc (`api/valorisation.py`, "valeur transportée" =
    # ce qui est facturé au client), `prix_achat_unitaire_eur` le coût d'acquisition. Les deux
    # sont figés en couple sur chaque ligne de composition à l'écriture (voir
    # [phase 30](../docs/phase/phase-30-historisation-prix.md)), jamais recalculés/agrégés
    # côté produit.
    prix_achat_unitaire_eur: Mapped[float] = mapped_column(
        Numeric(10, 2), server_default="0", nullable=False
    )
    prix_vente_unitaire_eur: Mapped[float] = mapped_column(
        Numeric(10, 2), server_default="0", nullable=False
    )
    supprime_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    modifie_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class BoiteProduitORM(Base):
    """Capacité d'un type de boîte pour un produit donné : combien d'unités de `produit_id`
    tiennent dans une boîte `boite_id` (voir
    [phase 17](../docs/phase/phase-17-produits-et-boites.md)). Déclarée côté boîte plutôt que
    côté produit — une même boîte peut déclarer des capacités pour plusieurs produits.
    """

    __tablename__ = "boite_produits"
    __table_args__ = (
        CheckConstraint("quantite_max > 0", name="ck_boite_produit_quantite_max_positive"),
    )

    boite_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("boites.id", ondelete="CASCADE"), primary_key=True
    )
    produit_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("produits.id", ondelete="CASCADE"), primary_key=True
    )
    quantite_max: Mapped[int] = mapped_column(nullable=False)

    boite: Mapped[BoiteORM] = relationship(back_populates="capacites")
    produit: Mapped[ProduitORM] = relationship()


class BoiteORM(Base):
    """Un type de boîte de conditionnement, avec son propre stock possédé (voir
    [phase 17](../docs/phase/phase-17-produits-et-boites.md)) — distinct du produit qu'elle
    contient.
    """

    __tablename__ = "boites"
    __table_args__ = (
        CheckConstraint("longueur_cm > 0", name="ck_boite_longueur_positive"),
        CheckConstraint("largeur_cm > 0", name="ck_boite_largeur_positive"),
        CheckConstraint("hauteur_cm > 0", name="ck_boite_hauteur_positive"),
        CheckConstraint("poids_kg >= 0", name="ck_boite_poids_non_negatif"),
        CheckConstraint("stock_total >= 0", name="ck_boite_stock_total_non_negatif"),
        CheckConstraint("prix_unitaire_eur >= 0", name="ck_boite_prix_non_negatif"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("entreprises.id"), nullable=False, index=True
    )
    nom: Mapped[str] = mapped_column(String(120), nullable=False)
    longueur_cm: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)
    largeur_cm: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)
    hauteur_cm: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)
    # Poids à vide — le poids du contenu est compté séparément (voir engine/composition.py).
    poids_kg: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    stock_total: Mapped[int] = mapped_column(nullable=False)
    # Coût de remplacement du contenant, prix de catalogue consultable (voir
    # [phase 20](../docs/phase/phase-20-prix-produits-boites-valorisation.md)) — jamais additionné
    # dans la valorisation d'un bloc, qui ne reflète que la valeur des produits transportés.
    prix_unitaire_eur: Mapped[float] = mapped_column(
        Numeric(10, 2), server_default="0", nullable=False
    )
    supprime_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    modifie_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    capacites: Mapped[list[BoiteProduitORM]] = relationship(
        back_populates="boite", cascade="all, delete-orphan"
    )


class StatutRelationClient(enum.Enum):
    BONNE = "bonne"
    NEUTRE = "neutre"
    DIFFICILE = "difficile"
    A_RISQUE = "a_risque"


class ClientORM(Base):
    """La personne/l'entreprise avec qui on est en relation (voir
    [phase 28](../docs/phase/phase-28-clients-contraintes-trajet.md)) — distinct du
    [Lieu][api.models.LieuORM] physique où on livre/récupère : un même client peut avoir
    plusieurs lieux. Jamais la destination directe d'un Bloc/Arrêt (voir `LieuORM.client_id`).
    """

    __tablename__ = "clients"
    __table_args__ = (
        CheckConstraint(
            "delai_paiement_jours >= 0", name="ck_client_delai_paiement_non_negatif"
        ),
        CheckConstraint(
            "remise_pourcentage >= 0 AND remise_pourcentage <= 100",
            name="ck_client_remise_pourcentage_bornee",
        ),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("entreprises.id"), nullable=False, index=True
    )
    nom: Mapped[str] = mapped_column(String(120), nullable=False)
    contact_nom: Mapped[str | None] = mapped_column(String(120), nullable=True)
    contact_telephone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    delai_paiement_jours: Mapped[int | None] = mapped_column(nullable=True)
    # Levier actionnable dans un calcul de marge (voir
    # [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md)) — contrairement à
    # `tarif_negocie_note` ci-dessous, une valeur numérique, pas juste une mémoire humaine.
    remise_pourcentage: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    # Mémoire du taux/remise convenu à l'oral/au contrat — pas un moteur de tarification.
    tarif_negocie_note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # Calculé (fréquence/valeur/tendance) + jugement humain, combinés (voir
    # [phase 29](../docs/phase/phase-29-historique-valeur-client.md)) — ajustable
    # indépendamment des indicateurs calculés, jamais écrasé par eux.
    statut_relation: Mapped[StatutRelationClient | None] = mapped_column(nullable=True)
    supprime_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    modifie_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class LieuORM(Base):
    """Un emplacement physique où on livre/récupère (voir
    [phase 28](../docs/phase/phase-28-clients-contraintes-trajet.md)) — la destination réelle
    rattachée à un `BlocORM`/`Arret` (`lieu_id`), jamais directement le
    [Client][api.models.ClientORM]. `client_id` nullable : un lieu peut être connu avant même
    de savoir quel client l'occupe.
    """

    __tablename__ = "lieux"
    __table_args__ = (
        CheckConstraint("hauteur_quai_cm IS NULL OR hauteur_quai_cm > 0", name="ck_lieu_hauteur_quai_positive"),
        CheckConstraint("tonnage_max_kg IS NULL OR tonnage_max_kg > 0", name="ck_lieu_tonnage_max_positif"),
        CheckConstraint(
            "gabarit_max_hauteur_cm IS NULL OR gabarit_max_hauteur_cm > 0",
            name="ck_lieu_gabarit_max_hauteur_positif",
        ),
        CheckConstraint(
            "gabarit_max_largeur_cm IS NULL OR gabarit_max_largeur_cm > 0",
            name="ck_lieu_gabarit_max_largeur_positif",
        ),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("entreprises.id"), nullable=False, index=True
    )
    nom: Mapped[str] = mapped_column(String(120), nullable=False)
    adresse: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # Saisies manuellement pour l'instant (pas de géocodage automatique) — posées dès
    # maintenant pour ne pas bloquer une future optimisation de tournée/calcul de distance
    # (voir vision.md, "Ambition à moyen terme").
    latitude: Mapped[float | None] = mapped_column(Numeric(9, 6), nullable=True)
    longitude: Mapped[float | None] = mapped_column(Numeric(9, 6), nullable=True)
    client_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("clients.id"), nullable=True)
    hauteur_quai_cm: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    horaire_livraison_debut: Mapped[time | None] = mapped_column(Time, nullable=True)
    horaire_livraison_fin: Mapped[time | None] = mapped_column(Time, nullable=True)
    # Accès poids lourd, détail combiné (voir phase 28) : champs chiffrés quand la contrainte
    # est connue sous cette forme, et `type_restriction_circulation` pour les cas non
    # réductibles à un chiffre (ex. "interdit 8h-10h") — jamais un simple booléen.
    tonnage_max_kg: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    gabarit_max_hauteur_cm: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    gabarit_max_largeur_cm: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    type_restriction_circulation: Mapped[str | None] = mapped_column(String(120), nullable=True)
    zone_faible_emission: Mapped[bool | None] = mapped_column(nullable=True)
    supprime_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    modifie_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class StatutValidationTerrain(enum.Enum):
    """Workflow brouillon → validé/rejeté d'une capture terrain saisie par un compte `EMPLOYE`
    (voir [phase 40](../docs/phase/phase-40-declaration-perte-produit.md)) — nommé de façon
    générique (pas `StatutDeclarationPerte`) car la
    [phase 41](../docs/phase/phase-41-capture-terrain-validation-qr.md) réutilise ce même enum
    sur `ObservationClientORM`/`ObservationLieuORM`/`IncidentOperationnelORM`. Défini ici (avant
    sa première utilisatrice, `ObservationClientORM`) plutôt qu'à côté de `DeclarationPerteORM`
    plus bas dans ce fichier — `default=StatutValidationTerrain.VALIDEE` est une expression
    Python évaluée immédiatement à la construction de la classe (contrairement aux annotations
    `Mapped[...]`, différées grâce à `from __future__ import annotations`), donc la définition de
    cet enum doit précéder syntaxiquement toutes les classes qui l'utilisent en valeur par
    défaut."""

    DECLAREE = "declaree"
    VALIDEE = "validee"
    REJETEE = "rejetee"


class CategorieObservationClient(enum.Enum):
    QUALITE = "qualite"
    DEFAUT = "defaut"
    COMPORTEMENT = "comportement"
    AUTRE = "autre"


class ObservationClientORM(Base):
    """Un constat daté et catégorisé sur le comportement/la relation avec un `ClientORM` (voir
    [phase 28](../docs/phase/phase-28-clients-contraintes-trajet.md)) — jamais un simple champ
    "notes" écrasé à chaque mise à jour, conformément à development-rules.md ("Modéliser pour
    l'accumulation").
    """

    __tablename__ = "observations_client"
    __table_args__ = (
        CheckConstraint("score IS NULL OR (score >= 1 AND score <= 5)", name="ck_observation_client_score_borne"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("entreprises.id"), nullable=False, index=True
    )
    client_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("clients.id"), nullable=False)
    categorie: Mapped[CategorieObservationClient] = mapped_column(nullable=False)
    # Signal numérique simple à côté du texte, pour une tendance quantitative sans analyse de
    # texte (voir [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md)).
    score: Mapped[int | None] = mapped_column(nullable=True)
    constate_le: Mapped[date] = mapped_column(Date, nullable=False)
    texte: Mapped[str] = mapped_column(String(1000), nullable=False)
    mission_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("missions.id"), nullable=True)
    # Rattachement fin à une Tache (voir
    # [phase 41](../docs/phase/phase-41-capture-terrain-validation-qr.md)) — permet au
    # QR-pointeur (qui encode un `trajet_id`) de retrouver précisément les observations en
    # attente d'un trajet via `Tache.trajet_id` ; `mission_id` ci-dessus reste tel quel pour les
    # saisies manager (pas forcément de tâche/trajet précis en tête), renseigné automatiquement
    # côté serveur pour une saisie terrain `EMPLOYE` (toujours faite depuis le contexte d'une
    # tâche).
    tache_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("taches.id"), nullable=True)
    # Affinité employé↔client (voir [phase 29](../docs/phase/phase-29-historique-valeur-client.md))
    # : une observation `COMPORTEMENT` avec cet employé renseigné capture "tel employé s'entend
    # bien avec ce client" — extension du journal existant plutôt qu'une nouvelle entité.
    employe_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("employes.id"), nullable=True)
    cree_par_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("utilisateurs.id"), nullable=False)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Workflow brouillon → validé/rejeté (voir
    # [phase 41](../docs/phase/phase-41-capture-terrain-validation-qr.md), réutilisant l'enum de
    # la [phase 40](../docs/phase/phase-40-declaration-perte-produit.md)) — défaut `VALIDEE`
    # pour les lignes déjà existantes/les saisies manager directes (jamais mises en attente
    # d'elles-mêmes), `DECLAREE` uniquement pour une saisie d'origine `EMPLOYE` (décision
    # applicative du routeur, pas ce défaut de colonne).
    statut: Mapped[StatutValidationTerrain] = mapped_column(
        default=StatutValidationTerrain.VALIDEE, nullable=False
    )
    valide_par_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("utilisateurs.id"), nullable=True
    )
    valide_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    commentaire_rejet: Mapped[str | None] = mapped_column(String(1000), nullable=True)


class CategorieObservationLieu(enum.Enum):
    QUALITE = "qualite"
    DEFAUT = "defaut"
    AUTRE = "autre"


class ObservationLieuORM(Base):
    """Un constat physique ponctuel sur un `LieuORM`, pas encore formalisé en champ stable (ex.
    "quai encombré ce jour-là") — voir
    [phase 28](../docs/phase/phase-28-clients-contraintes-trajet.md).
    """

    __tablename__ = "observations_lieu"

    id: Mapped[uuid.UUID] = _uuid_pk()
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("entreprises.id"), nullable=False, index=True
    )
    lieu_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("lieux.id"), nullable=False)
    categorie: Mapped[CategorieObservationLieu] = mapped_column(nullable=False)
    constate_le: Mapped[date] = mapped_column(Date, nullable=False)
    texte: Mapped[str] = mapped_column(String(1000), nullable=False)
    mission_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("missions.id"), nullable=True)
    # Voir `ObservationClientORM.tache_id` ci-dessus — même rattachement fin pour le
    # QR-pointeur de la [phase 41](../docs/phase/phase-41-capture-terrain-validation-qr.md).
    tache_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("taches.id"), nullable=True)
    cree_par_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("utilisateurs.id"), nullable=False)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Voir `ObservationClientORM.statut` ci-dessus.
    statut: Mapped[StatutValidationTerrain] = mapped_column(
        default=StatutValidationTerrain.VALIDEE, nullable=False
    )
    valide_par_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("utilisateurs.id"), nullable=True
    )
    valide_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    commentaire_rejet: Mapped[str | None] = mapped_column(String(1000), nullable=True)


class Journee(Base):
    """Le temps alloué à la validation des tâches des missions — regroupe une ou plusieurs
    [Mission][api.models.Mission] sur une période donnée (voir
    [phase 6](../docs/phase/phase-6-missions-trajets.md)).
    """

    __tablename__ = "journees"
    __table_args__ = (
        UniqueConstraint("entreprise_id", "date", name="uq_journee_entreprise_date"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("entreprises.id"), nullable=False, index=True
    )
    date: Mapped[date] = mapped_column(Date, nullable=False)
    # NULL = actif ; une date = à la corbeille depuis cet instant (voir phase 6, mécanisme de
    # corbeille avec restauration sous 7 jours — jamais de suppression physique via l'API).
    supprime_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    modifie_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Employe(Base):
    """Une personne affectée à une mission — distincte des comptes `Utilisateur` de l'app
    (voir [phase 6](../docs/phase/phase-6-missions-trajets.md)) : un employé de terrain n'a pas
    forcément de compte applicatif.
    """

    __tablename__ = "employes"
    __table_args__ = (
        CheckConstraint(
            "taux_horaire_eur IS NULL OR taux_horaire_eur >= 0",
            name="ck_employe_taux_horaire_non_negatif",
        ),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("entreprises.id"), nullable=False, index=True
    )
    nom: Mapped[str] = mapped_column(String(120), nullable=False)
    # Sur `Employe`, pas `Utilisateur` (voir
    # [phase 31](../docs/phase/phase-31-aptitude-disponibilite-ressources.md)) : un
    # `Utilisateur` peut être un compte synthétique partagé (phase 26), pas forcément une
    # vraie personne identifiée — un `Employe` l'est toujours.
    telephone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    # Taux de coût estimé pour le calcul de marge, pas un système de paie (voir
    # [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md)) — donnée sensible,
    # strictement invisible au rôle `employe` (garde-fou serveur, voir `api/routers/employes.py`),
    # jamais lu en direct par `api/marge.py` : figé sur la `Tache` au moment de son exécution.
    taux_horaire_eur: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    supprime_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    modifie_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class HabiliteEmploye(Base):
    """Une habilitation/compétence déclarée pour un employé (voir
    [phase 31](../docs/phase/phase-31-aptitude-disponibilite-ressources.md)) — ex. "Permis
    poids lourd C" — structurée et datée plutôt qu'un champ texte libre, pour qu'une
    expiration soit détectable automatiquement (voir development-rules.md, "Modéliser pour
    l'accumulation").
    """

    __tablename__ = "habilitations_employe"

    id: Mapped[uuid.UUID] = _uuid_pk()
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("entreprises.id"), nullable=False, index=True
    )
    employe_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("employes.id"), nullable=False)
    libelle: Mapped[str] = mapped_column(String(120), nullable=False)
    expire_le: Mapped[date | None] = mapped_column(Date, nullable=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class IndisponibiliteEmploye(Base):
    """Une période d'indisponibilité déclarée pour un employé (congé, absence — voir
    [phase 31](../docs/phase/phase-31-aptitude-disponibilite-ressources.md)) — seules les
    exceptions sont saisies, jamais un calendrier de disponibilité positif complet : plus
    simple à saisir et suffisant pour le seul usage visé (avertir si un employé
    indisponible est affecté sur cette période).
    """

    __tablename__ = "indisponibilites_employe"
    __table_args__ = (
        CheckConstraint("fin_le >= debut_le", name="ck_indisponibilite_periode_coherente"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("entreprises.id"), nullable=False, index=True
    )
    employe_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("employes.id"), nullable=False)
    debut_le: Mapped[date] = mapped_column(Date, nullable=False)
    fin_le: Mapped[date] = mapped_column(Date, nullable=False)
    motif: Mapped[str | None] = mapped_column(String(255), nullable=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class StatutMission(enum.Enum):
    PLANIFIEE = "planifiee"
    EN_COURS = "en_cours"
    TERMINEE = "terminee"


mission_employes = Table(
    "mission_employes",
    Base.metadata,
    Column(
        "mission_id",
        UUID(as_uuid=True),
        ForeignKey("missions.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "employe_id",
        UUID(as_uuid=True),
        ForeignKey("employes.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class Mission(Base):
    """Un ou plusieurs employés affectés à un ou plusieurs trajets (voir
    [phase 6](../docs/phase/phase-6-missions-trajets.md)). Pas de flotte de camions ici : les
    camions se rattachent aux tâches individuelles (voir `Tache.camion_id`), pas à la mission.
    """

    __tablename__ = "missions"

    id: Mapped[uuid.UUID] = _uuid_pk()
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("entreprises.id"), nullable=False, index=True
    )
    nom: Mapped[str] = mapped_column(String(120), nullable=False)
    # Pas d'ondelete : RESTRICT (défaut) — filet de sécurité pour le script de purge, voir
    # phase 6. La suppression normale via l'API est toujours une mise en corbeille (UPDATE),
    # jamais un DELETE réel.
    journee_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("journees.id"), nullable=False)
    statut: Mapped[StatutMission] = mapped_column(default=StatutMission.PLANIFIEE, nullable=False)
    supprime_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    modifie_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    employes: Mapped[list[Employe]] = relationship(secondary=mission_employes)

    @property
    def employe_ids(self) -> list[uuid.UUID]:
        """Projection pour `MissionLecture` (`from_attributes=True`) — l'attribut ORM réel est
        `employes` (liste d'objets `Employe`), pas une liste d'ids.
        """
        return [employe.id for employe in self.employes]


class Trajet(Base):
    """Une séquence ordonnée de tâches au sein d'une mission (voir
    [phase 6](../docs/phase/phase-6-missions-trajets.md)).
    """

    __tablename__ = "trajets"
    __table_args__ = (
        CheckConstraint(
            "distance_km IS NULL OR distance_km > 0", name="ck_trajet_distance_positive"
        ),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("entreprises.id"), nullable=False, index=True
    )
    mission_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("missions.id"), nullable=False)
    nom: Mapped[str] = mapped_column(String(120), nullable=False)
    # Saisie manuelle pour l'instant (voir
    # [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md)) — une vraie estimation
    # depuis les coordonnées des Lieux (phase 28) est un chantier de routage à part entière,
    # hors périmètre ici. Sert au coût variable du camion (`api/marge.py`).
    distance_km: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    supprime_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    modifie_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class CategorieFraisTrajet(enum.Enum):
    PEAGE = "peage"
    PARKING = "parking"
    AMENDE = "amende"
    AUTRE = "autre"


class FraisTrajetORM(Base):
    """Un frais divers daté et catégorisé rattaché à un `Trajet` (péage, parking, amende — voir
    [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md)) — même logique que les
    journaux d'observations/incidents déjà posés (phases 28/34) : jamais un montant noyé dans
    un commentaire libre. Nourrit `api/marge.py`, jamais modifié ensuite (un frais constaté est
    un fait daté, pas une valeur courante à tenir à jour).
    """

    __tablename__ = "frais_trajet"
    __table_args__ = (
        CheckConstraint("montant_eur >= 0", name="ck_frais_trajet_montant_non_negatif"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("entreprises.id"), nullable=False, index=True
    )
    trajet_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("trajets.id"), nullable=False)
    categorie: Mapped[CategorieFraisTrajet] = mapped_column(nullable=False)
    montant_eur: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    constate_le: Mapped[date] = mapped_column(Date, nullable=False)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Arret(Base):
    """Un lieu/étape d'un trajet (ex. un client), avec un rang de passage. Un même arrêt peut
    porter plusieurs tâches (ex. dépôt et récupération au même endroit) — voir
    [phase 6](../docs/phase/phase-6-missions-trajets.md).
    """

    __tablename__ = "arrets"
    __table_args__ = (
        CheckConstraint("rang >= 0", name="ck_arret_rang_non_negatif"),
        UniqueConstraint("trajet_id", "rang", name="uq_arret_trajet_rang"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("entreprises.id"), nullable=False, index=True
    )
    trajet_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("trajets.id"), nullable=False)
    libelle: Mapped[str] = mapped_column(String(120), nullable=False)
    rang: Mapped[int] = mapped_column(nullable=False)
    # Rattachement optionnel à un Lieu formel — voir `BlocORM.lieu_id` ci-dessus, même principe
    # (secours par `libelle` texte libre, SET NULL).
    lieu_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("lieux.id", ondelete="SET NULL"), nullable=True
    )
    supprime_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    modifie_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class TypeTache(enum.Enum):
    CHARGEMENT = "chargement"
    DEPOT = "depot"
    RECUPERATION = "recuperation"
    DECHARGEMENT = "dechargement"


tache_blocs = Table(
    "tache_blocs",
    Base.metadata,
    Column(
        "tache_id",
        UUID(as_uuid=True),
        ForeignKey("taches.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "bloc_id",
        UUID(as_uuid=True),
        ForeignKey("blocs.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class Tache(Base):
    """L'unité de travail concrète d'un trajet : charger le camion, déposer ou récupérer des
    blocs à un arrêt, ou décharger le camion (voir
    [phase 6](../docs/phase/phase-6-missions-trajets.md)). Un arrêt est obligatoire pour un
    dépôt/une récupération, absent pour un chargement/déchargement (fait au dépôt) — imposé à
    la fois par `ck_tache_arret_coherent_avec_type` ici et par un `model_validator` côté
    Pydantic (défense en profondeur, même principe que Bloc/Camion).
    """

    __tablename__ = "taches"
    __table_args__ = (
        UniqueConstraint("trajet_id", "rang", name="uq_tache_trajet_rang"),
        CheckConstraint(
            "(type_tache IN ('DEPOT', 'RECUPERATION') AND arret_id IS NOT NULL) OR "
            "(type_tache IN ('CHARGEMENT', 'DECHARGEMENT') AND arret_id IS NULL)",
            name="ck_tache_arret_coherent_avec_type",
        ),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("entreprises.id"), nullable=False, index=True
    )
    trajet_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("trajets.id"), nullable=False)
    type_tache: Mapped[TypeTache] = mapped_column(nullable=False)
    rang: Mapped[int] = mapped_column(nullable=False)
    # Pas d'ondelete : RESTRICT — un camion référencé par une tâche ne peut pas être supprimé
    # sans discussion (voir phase 6).
    camion_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("camions.id"), nullable=False)
    arret_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("arrets.id"), nullable=True)
    # Qui a réellement exécuté la tâche (voir
    # [phase 29](../docs/phase/phase-29-historique-valeur-client.md)) — nullable car une tâche
    # générée par la planification automatique (phase 13) n'a pas d'exécutant avant le terrain.
    # `Mission.employes` ne suffit pas : plusieurs employés peuvent être sur la même mission,
    # ce champ dit précisément qui a rencontré le client à cet arrêt.
    execute_par_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("employes.id"), nullable=True
    )
    # Horodatages d'exécution réelle sur le terrain, distincts de `cree_le`/`modifie_le`
    # (métadonnées d'enregistrement en base) — nullables, renseignés par l'app terrain au
    # moment du chargement/dépôt, pas à la création de la tâche.
    debute_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    termine_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Coûts figés au moment précis où `debute_le` est renseigné pour la première fois (voir
    # [phase 32](../docs/phase/phase-32-couts-exploitation-marge.md)), copiés depuis
    # `CamionORM.cout_par_km_eur`/`cout_fixe_journalier_eur` et `Employe.taux_horaire_eur` à cet
    # instant — jamais fournis par le client, jamais relus en direct ensuite par `api/marge.py`
    # (même principe que le prix figé sur la composition, phase 30) : l'exécutant ou le camion
    # réel peuvent encore changer après ce point, pas les coûts déjà figés. `taux_horaire_eur`
    # étant une donnée sensible ([phase 32](../docs/phase/phase-32-couts-exploitation-marge.md)),
    # `cout_horaire_execution_eur` est invisible au rôle `employe` au même titre (garde-fou
    # serveur, voir `api/routers/taches.py`).
    cout_horaire_execution_eur: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    cout_camion_par_km_eur: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    cout_camion_fixe_journalier_eur: Mapped[float | None] = mapped_column(
        Numeric(8, 2), nullable=True
    )
    supprime_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    modifie_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    blocs: Mapped[list[BlocORM]] = relationship(secondary=tache_blocs)

    @property
    def bloc_ids(self) -> list[uuid.UUID]:
        """Projection pour `TacheLecture` (`from_attributes=True`) — l'attribut ORM réel est
        `blocs` (liste d'objets `BlocORM`), pas une liste d'ids.
        """
        return [bloc.id for bloc in self.blocs]


class StatutCalcul(enum.Enum):
    SUCCES = "succes"
    ECHEC = "echec"


class CalculORM(Base):
    """Un calcul de plan de chargement lancé par un utilisateur — sert d'historique (voir
    [phase 5](../docs/phase/phase-5-application-mobile.md)). Le résultat détaillé (positions,
    ordre de chargement, alertes, couleurs par bloc) est stocké en JSONB plutôt que normalisé
    en tables séparées : c'est un objet de calcul figé, toujours lu en bloc, jamais interrogé
    champ par champ — la normalisation n'apporterait rien ici (voir development-rules.md,
    "pas de sur-architecture").
    """

    __tablename__ = "calculs"

    id: Mapped[uuid.UUID] = _uuid_pk()
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("entreprises.id"), nullable=False, index=True
    )
    lance_par_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("utilisateurs.id", ondelete="CASCADE"), nullable=False
    )
    # NULL si le calcul a été lancé en mode ad hoc (camion_ids/bloc_ids fournis directement).
    # SET NULL (pas RESTRICT) : un calcul est un historique figé, la suppression réelle d'une
    # mission (via le script de purge, jamais l'API) ne doit jamais l'effacer.
    mission_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("missions.id", ondelete="SET NULL"), nullable=True
    )
    camion_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    bloc_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    marge_cm: Mapped[float] = mapped_column(Numeric(6, 2), nullable=False)
    marge_volume_ratio: Mapped[float] = mapped_column(Numeric(4, 3), nullable=False)
    statut: Mapped[StatutCalcul] = mapped_column(nullable=False)
    resultat: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class TypeEntitePieceJointe(enum.Enum):
    """`INCIDENT` ajouté par une révision Alembic dédiée (voir
    [phase 34](../docs/phase/phase-34-journal-incidents-operationnels.md)), même principe que
    `RoleUtilisateur.ADMIN` en [phase 24](../docs/phase/phase-24-multi-tenant-fondations.md) —
    valeur ajoutée séparément de la table `pieces_jointes` d'origine ([phase 33](
    ../docs/phase/phase-33-pieces-jointes-generiques.md)), qui ne la connaissait pas encore."""

    OBSERVATION_CLIENT = "observation_client"
    OBSERVATION_LIEU = "observation_lieu"
    TACHE = "tache"
    INCIDENT = "incident"


class PieceJointeORM(Base):
    """Pièce jointe binaire réutilisable (photo, PDF) — voir
    [phase 33](../docs/phase/phase-33-pieces-jointes-generiques.md). Rattachement par
    `(type_entite, entite_id)` plutôt qu'un champ binaire dupliqué sur chaque entité qui
    pourrait en avoir besoin (3+ cas d'usage réels déjà identifiés) ; pas de contrainte FK
    stricte sur `entite_id` (polymorphique par construction) — la cohérence
    `type_entite`/`entite_id` et son isolation tenant sont validées en applicatif à l'écriture
    (voir `api/routers/pieces_jointes.py::_verifier_entite_ou_404`), jamais supposées.

    Contenu stocké directement en base (`LargeBinary`), même choix que
    `EntrepriseORM.logo` — tranché explicitement avec l'utilisateur au moment de coder cette
    phase plutôt que de dupliquer ce choix sans le rediscuter (la phase l'imposait, un stockage
    objet externe étant l'alternative envisagée) ; à réévaluer si le volume réel dépasse ce que
    Postgres absorbe confortablement.
    """

    __tablename__ = "pieces_jointes"

    id: Mapped[uuid.UUID] = _uuid_pk()
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("entreprises.id"), nullable=False, index=True
    )
    type_entite: Mapped[TypeEntitePieceJointe] = mapped_column(nullable=False)
    entite_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    nom_fichier: Mapped[str] = mapped_column(String(255), nullable=False)
    type_mime: Mapped[str] = mapped_column(String(50), nullable=False)
    taille_octets: Mapped[int] = mapped_column(nullable=False)
    contenu: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    cree_par_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("utilisateurs.id"), nullable=False)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CategorieIncidentOperationnel(enum.Enum):
    RETARD = "retard"
    DOMMAGE = "dommage"
    ACCIDENT = "accident"
    AUTRE = "autre"


class IncidentOperationnelORM(Base):
    """Constat daté et catégorisé côté exécution — symétrique du journal d'observations
    Client/Lieu de la [phase 28](../docs/phase/phase-28-clients-contraintes-trajet.md), mais
    côté Mission/Trajet/Tâche/Camion/Bloc (voir
    [phase 34](../docs/phase/phase-34-journal-incidents-operationnels.md)). Contexte homogène
    (tout lié à une même exécution terrain) : une seule table plutôt que cinq comme en phase 28,
    où Client/Lieu ont des catégories d'observation distinctes.

    Rattachement à *exactement une* des cinq entités (contrainte CHECK
    `ck_incident_rattachement_unique`) — jamais orphelin, jamais ambigu.
    """

    __tablename__ = "incidents_operationnels"
    __table_args__ = (
        CheckConstraint(
            "(mission_id IS NOT NULL)::int + (trajet_id IS NOT NULL)::int"
            " + (tache_id IS NOT NULL)::int + (camion_id IS NOT NULL)::int"
            " + (bloc_id IS NOT NULL)::int = 1",
            name="ck_incident_rattachement_unique",
        ),
        CheckConstraint(
            "cout_estime_eur IS NULL OR cout_estime_eur >= 0",
            name="ck_incident_cout_estime_non_negatif",
        ),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("entreprises.id"), nullable=False, index=True
    )
    categorie: Mapped[CategorieIncidentOperationnel] = mapped_column(nullable=False)
    constate_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    texte: Mapped[str] = mapped_column(String(1000), nullable=False)
    # Nourrit `api/marge.py` pour les incidents rattachés à un trajet/mission/tâche (voir
    # `cout_incidents_trajet`) — jamais pour Camion/Bloc, faute d'attribution non ambiguë à un
    # trajet ou une mission précise (même logique que l'exclusion des frais divers de la marge
    # client en phase 32).
    cout_estime_eur: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    mission_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("missions.id"), nullable=True)
    trajet_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("trajets.id"), nullable=True)
    tache_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("taches.id"), nullable=True)
    camion_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("camions.id"), nullable=True)
    bloc_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("blocs.id"), nullable=True)
    # NULL = actif ; une date = à la corbeille depuis cet instant (même mécanisme que
    # `api/corbeille.py`, sans cascade — un incident n'a pas d'enfant). Axe orthogonal au statut
    # brouillon/validé/rejeté ci-dessous (voir
    # [phase 41](../docs/phase/phase-41-capture-terrain-validation-qr.md)) : un incident
    # `REJETEE` reste consultable comme trace, la corbeille reste réservée à une suppression
    # volontaire d'un incident déjà traité — jamais fusionnés.
    supprime_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cree_par_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("utilisateurs.id"), nullable=False)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    modifie_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    # Workflow brouillon → validé/rejeté (voir
    # [phase 41](../docs/phase/phase-41-capture-terrain-validation-qr.md), réutilisant l'enum de
    # la [phase 40](../docs/phase/phase-40-declaration-perte-produit.md)) — défaut `VALIDEE` pour
    # les lignes déjà existantes/les saisies manager directes (décision 5 de la phase 41 : une
    # saisie manager n'est jamais mise en attente d'elle-même), `DECLAREE` uniquement pour une
    # saisie d'origine `EMPLOYE` (décision applicative du routeur). `cout_estime_eur` ci-dessus
    # reste fixé à la création (pas figé à la validation comme `DeclarationPerteORM`) — voir
    # `api/marge.py::cout_incidents_trajet`, qui ne compte que les incidents `VALIDEE`.
    statut: Mapped[StatutValidationTerrain] = mapped_column(
        default=StatutValidationTerrain.VALIDEE, nullable=False
    )
    valide_par_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("utilisateurs.id"), nullable=True
    )
    valide_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    commentaire_rejet: Mapped[str | None] = mapped_column(String(1000), nullable=True)


class DeclarationPerteORM(Base):
    """Perte de produit constatée sur le terrain (casse/manquant) à une tâche de dépôt ou de
    récupération (voir [phase 40](../docs/phase/phase-40-declaration-perte-produit.md)) —
    entité dédiée, distincte d'`IncidentOperationnelORM` (texte libre catégorisé, pas structuré
    par produit). Écriture ouverte au rôle `EMPLOYE` (une première pour ce projet) tant que le
    statut reste `DECLAREE` : sans effet sur le stock/la marge avant validation par un
    `RESPONSABLE_LOGISTIQUE`, pour ne jamais laisser une erreur de saisie terrain affecter la
    donnée financière directement.

    Pas de corbeille/`modifie_le` ici, contrairement à `IncidentOperationnelORM` : un statut
    `REJETEE` sert déjà de trace permanente, aucune suppression physique n'est jamais possible
    via l'API, donc aucun état supplémentaire à restaurer.
    """

    __tablename__ = "declarations_perte"
    __table_args__ = (
        CheckConstraint(
            "cout_total_eur IS NULL OR cout_total_eur >= 0",
            name="ck_declaration_perte_cout_total_non_negatif",
        ),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("entreprises.id"), nullable=False, index=True
    )
    tache_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("taches.id"), nullable=False)
    # list[{"produit_id": str, "quantite_perdue": int}] à l'écriture — une fois validée, chaque
    # ligne porte aussi "prix_achat_unitaire_eur_au_moment" (figé à la validation, voir
    # `api/routers/declarations_perte.py`), même pattern que `BlocORM.composition`.
    lignes: Mapped[list[dict[str, object]]] = mapped_column(JSONB, nullable=False)
    statut: Mapped[StatutValidationTerrain] = mapped_column(
        default=StatutValidationTerrain.DECLAREE, nullable=False
    )
    declare_par_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("utilisateurs.id"), nullable=False
    )
    declare_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    valide_par_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("utilisateurs.id"), nullable=True
    )
    valide_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    commentaire_rejet: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    # Figé au moment de la validation seulement (voir `api/marge.py::cout_pertes_trajet`) =
    # Σ quantite_perdue × Produit.prix_achat_unitaire_eur à cet instant, jamais recalculé après
    # coup — même principe que le prix figé sur la composition (phase 30).
    cout_total_eur: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
