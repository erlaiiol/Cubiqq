"""Génération des fiches PDF logistiques (voir
[phase 19](../docs/phase/phase-19-fiches-pdf-logistiques.md)) : une fiche trajet (itinéraire) et
une fiche client par arrêt (quantités livrées/récupérées, à signer).

Vit dans `api/` plutôt que `engine/` : `Mission`/`Trajet`/`Arret`/`Tache` n'ont jamais eu de
miroir domaine pur (introduits directement en persistance en phase 6, contrairement à
`Bloc`/`Camion`) — cohérent avec `api/mission_taches.py`/`api/composition.py`/
`api/stock_produits.py`, qui opèrent déjà directement sur les objets ORM.

Chaque fiche est un document PDF indépendant (pas de fusion) : le responsable logistique imprime
et agrafe lui-même les fiches pertinentes (voir décision actée en phase 19). La pagination
automatique de fpdf2 (`set_auto_page_break`) laisse un tableau se poursuivre sur une nouvelle
page sans limite arbitraire du nombre de lignes.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from fpdf import FPDF
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.composition import lignes_depuis_composition
from api.entreprise import obtenir_entreprise
from api.models import Arret, CamionORM, Journee, Mission, ProduitORM, Tache, Trajet, TypeTache
from api.valorisation import valeur_trajet

_MARGE_MM = 10.0
_LARGEUR_UTILE_MM = 190.0  # A4 (210mm) moins les marges gauche/droite.
_HAUTEUR_LOGO_MM = 18.0


def _texte_sur(texte: str) -> str:
    """La police core "Helvetica" ne supporte pas certains caractères Unicode (ex. le tiret
    cadratin "—", `FPDFUnicodeEncodingException` à l'exécution — piège rencontré et documenté
    en [phase 19](../docs/phase/phase-19-fiches-pdf-logistiques.md) pour les séparateurs internes
    à ce module). Toute chaîne dynamique (nom de trajet/mission/arrêt/camion/produit saisi par
    l'utilisateur) doit passer par ce sanitizer avant d'être rendue : ces noms ne sont jamais
    garantis exempts de ce caractère, contrairement aux séparateurs choisis dans ce fichier.
    """
    return texte.replace("—", "-").replace("–", "-")


def _demarrer_document(
    db: Session, entreprise_id: uuid.UUID, titre: str, sous_titre: str
) -> FPDF:
    """En-tête commun aux deux fiches : logo (si configuré, voir `api/entreprise.py`), titre,
    sous-titre. Retourne le document prêt à recevoir le contenu spécifique de chaque fiche.
    """
    pdf = FPDF(format="A4")
    pdf.set_margins(_MARGE_MM, _MARGE_MM, _MARGE_MM)
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    entreprise = obtenir_entreprise(db, entreprise_id)
    y_titre = _MARGE_MM
    if entreprise.logo is not None:
        pdf.image(entreprise.logo, x=_MARGE_MM, y=_MARGE_MM, h=_HAUTEUR_LOGO_MM)
        y_titre = _MARGE_MM + _HAUTEUR_LOGO_MM + 4

    pdf.set_xy(_MARGE_MM, y_titre)
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 8, titre, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 11)
    pdf.set_text_color(90, 90, 90)
    pdf.cell(0, 6, sous_titre, new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0, 0, 0)
    pdf.ln(4)
    return pdf


def _contexte_trajet(db: Session, trajet: Trajet) -> tuple[Mission, Journee]:
    mission = db.get(Mission, trajet.mission_id)
    assert mission is not None
    journee = db.get(Journee, mission.journee_id)
    assert journee is not None
    return mission, journee


def generer_fiche_trajet(db: Session, trajet: Trajet) -> bytes:
    mission, journee = _contexte_trajet(db, trajet)
    arrets = list(
        db.scalars(
            select(Arret)
            .where(Arret.trajet_id == trajet.id, Arret.supprime_le.is_(None))
            .order_by(Arret.rang)
        )
    )
    taches = list(
        db.scalars(
            select(Tache)
            .where(Tache.trajet_id == trajet.id, Tache.supprime_le.is_(None))
            .order_by(Tache.rang)
        )
    )
    noms_camions = sorted(
        {
            _texte_sur(camion.nom)
            for t in taches
            if (camion := db.get(CamionORM, t.camion_id)) is not None
        }
    )

    pdf = _demarrer_document(
        db,
        trajet.entreprise_id,
        "Fiche trajet",
        f"{_texte_sur(trajet.nom)} - {_texte_sur(mission.nom)} - {journee.date.isoformat()}",
    )
    pdf.set_font("Helvetica", "", 11)
    pdf.cell(
        0,
        7,
        "Camion(s) : " + (", ".join(noms_camions) or "aucun"),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.cell(
        0,
        7,
        f"Valeur totale transportée : {valeur_trajet(db, trajet.id):.2f} EUR",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(4)

    largeurs = (15.0, 115.0, 60.0)
    en_tetes = ("#", "Arrêt", "Opération(s)")
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_fill_color(230, 230, 230)
    for largeur, en_tete in zip(largeurs, en_tetes, strict=True):
        pdf.cell(largeur, 8, en_tete, border=1, fill=True)
    pdf.ln()

    pdf.set_font("Helvetica", "", 10)
    for arret in arrets:
        operations = sorted({t.type_tache.value for t in taches if t.arret_id == arret.id})
        valeurs = (str(arret.rang + 1), _texte_sur(arret.libelle), ", ".join(operations))
        for largeur, valeur in zip(largeurs, valeurs, strict=True):
            pdf.cell(largeur, 8, valeur, border=1)
        pdf.ln()

    return bytes(pdf.output())


@dataclass(frozen=True)
class _LigneProduit:
    nom: str
    quantite: int
    prix_unitaire_eur: float
    valeur_totale_eur: float


def _quantites_par_produit(db: Session, taches_du_type: list[Tache]) -> list[_LigneProduit]:
    quantites: dict[uuid.UUID, int] = {}
    for tache in taches_du_type:
        for bloc in tache.blocs:
            for ligne in lignes_depuis_composition(bloc.composition):
                produit_id = uuid.UUID(ligne.produit_id)
                quantites[produit_id] = quantites.get(produit_id, 0) + ligne.quantite

    lignes = []
    for produit_id, quantite in quantites.items():
        produit = db.get(ProduitORM, produit_id)
        nom = _texte_sur(produit.nom) if produit is not None else str(produit_id)
        prix_unitaire = float(produit.prix_vente_unitaire_eur) if produit is not None else 0.0
        lignes.append(
            _LigneProduit(
                nom=nom,
                quantite=quantite,
                prix_unitaire_eur=prix_unitaire,
                valeur_totale_eur=prix_unitaire * quantite,
            )
        )
    lignes.sort(key=lambda ligne: ligne.nom)
    return lignes


def _section_fiche_client(
    pdf: FPDF, titre: str, libelle_signature: str, lignes: list[_LigneProduit]
) -> None:
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 9, titre, new_x="LMARGIN", new_y="NEXT")

    largeurs = (95.0, 30.0, 30.0, 35.0)
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_fill_color(230, 230, 230)
    pdf.cell(largeurs[0], 8, "Produit", border=1, fill=True)
    pdf.cell(largeurs[1], 8, "Quantité", border=1, fill=True)
    pdf.cell(largeurs[2], 8, "Prix unit.", border=1, fill=True)
    pdf.cell(largeurs[3], 8, "Valeur", border=1, fill=True)
    pdf.ln()

    pdf.set_font("Helvetica", "", 10)
    if lignes:
        for ligne in lignes:
            pdf.cell(largeurs[0], 8, ligne.nom, border=1)
            pdf.cell(largeurs[1], 8, str(ligne.quantite), border=1)
            pdf.cell(largeurs[2], 8, f"{ligne.prix_unitaire_eur:.2f} EUR", border=1)
            pdf.cell(largeurs[3], 8, f"{ligne.valeur_totale_eur:.2f} EUR", border=1)
            pdf.ln()
        total = sum(ligne.valeur_totale_eur for ligne in lignes)
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(sum(largeurs[:3]), 8, "Total", border=1)
        pdf.cell(largeurs[3], 8, f"{total:.2f} EUR", border=1)
        pdf.ln()
    else:
        pdf.cell(sum(largeurs), 8, "(aucun produit renseigné)", border=1)
        pdf.ln()

    pdf.ln(8)
    pdf.set_font("Helvetica", "", 11)
    pdf.cell(0, 6, f"{libelle_signature} : " + "_" * 40, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)
    pdf.cell(0, 6, "Commentaire (manquement / erreur constatée) :", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(_LARGEUR_UTILE_MM, 16, "", border=1, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(10)


def generer_fiche_client(db: Session, arret: Arret) -> bytes:
    trajet = db.get(Trajet, arret.trajet_id)
    assert trajet is not None
    mission, journee = _contexte_trajet(db, trajet)
    taches = list(
        db.scalars(
            select(Tache).where(Tache.arret_id == arret.id, Tache.supprime_le.is_(None))
        )
    )

    pdf = _demarrer_document(
        db,
        arret.entreprise_id,
        "Fiche client",
        f"{_texte_sur(arret.libelle)} - {_texte_sur(trajet.nom)} - {journee.date.isoformat()}",
    )

    sections = (
        (TypeTache.DEPOT, "Produits livrés", "Signature - bonne réception"),
        (TypeTache.RECUPERATION, "Produits récupérés", "Signature - bon enlèvement"),
    )
    au_moins_une_section = False
    for type_tache, titre, libelle_signature in sections:
        taches_du_type = [t for t in taches if t.type_tache == type_tache]
        if not taches_du_type:
            continue
        au_moins_une_section = True
        lignes = _quantites_par_produit(db, taches_du_type)
        _section_fiche_client(pdf, titre, libelle_signature, lignes)

    if not au_moins_une_section:
        pdf.set_font("Helvetica", "", 11)
        pdf.cell(
            0,
            8,
            "Aucun dépôt ni récupération enregistré à cet arrêt.",
            new_x="LMARGIN",
            new_y="NEXT",
        )

    return bytes(pdf.output())
