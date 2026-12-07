import { createColumnHelper, flexRender, getCoreRowModel, useReactTable } from "@tanstack/react-table";
import { useEffect, useMemo, useState } from "react";
import QRCode from "qrcode";
import { comptesApi } from "../api/comptes";
import { ApiError } from "../api/client";
import type { CompteProvisionneCreeLecture, CompteProvisionneEcriture, CompteProvisionneLecture } from "../api/types";

const COMPTE_VIDE: CompteProvisionneEcriture = { libelle: "", duree_expiration_jours: 90 };

const DUREES_PRESETS = [1, 7, 30, 90] as const;

const LIBELLES_STATUT: Record<CompteProvisionneLecture["statut"], string> = {
  actif: "Actif",
  revoque: "Révoqué",
  expire: "Expiré",
};

/** Panneau affiché une seule fois après la création d'un compte — identifiant/mot de
 * passe/lien de connexion ne sont plus jamais récupérables une fois fermé (voir
 * `api/schemas.py::SecretsCompteProvisionneLecture`), même principe que l'écran Flutter
 * équivalent (`comptes_provisionnes_screen.dart`), avec QR code et partage. */
function PanneauSecretsCompte({
  cree,
  onFermer,
}: {
  cree: CompteProvisionneCreeLecture;
  onFermer: () => void;
}) {
  const [qrUrl, setQrUrl] = useState<string | null>(null);
  const [messageCopie, setMessageCopie] = useState<string | null>(null);

  useEffect(() => {
    let annule = false;
    QRCode.toDataURL(cree.secrets.lien_connexion, { width: 160, margin: 1 })
      .then((url) => {
        if (!annule) setQrUrl(url);
      })
      .catch(() => {
        if (!annule) setQrUrl(null);
      });
    return () => {
      annule = true;
    };
  }, [cree.secrets.lien_connexion]);

  async function copier(label: string, valeur: string): Promise<void> {
    try {
      await navigator.clipboard.writeText(valeur);
      setMessageCopie(`${label} copié.`);
    } catch {
      setMessageCopie(`Impossible de copier ${label.toLowerCase()}.`);
    }
  }

  async function partager(): Promise<void> {
    if (navigator.share) {
      try {
        await navigator.share({ text: cree.secrets.lien_connexion, title: "Lien de connexion Cubiqq" });
      } catch {
        // Partage annulé par l'utilisateur — rien à faire.
      }
    } else {
      await copier("Lien de connexion", cree.secrets.lien_connexion);
    }
  }

  return (
    <div className="panneau-details panneau-secrets-compte">
      <p role="alert" className="message-avertissement">
        Identifiant, mot de passe et lien de connexion ne seront plus jamais affichés après la
        fermeture de ce panneau — transmettez-les dès maintenant à la personne concernée.
      </p>
      {messageCopie && <p>{messageCopie}</p>}
      <dl>
        <dt>Identifiant</dt>
        <dd>
          <code>{cree.secrets.identifiant}</code>{" "}
          <button type="button" onClick={() => copier("Identifiant", cree.secrets.identifiant)}>
            Copier
          </button>
        </dd>
        <dt>Mot de passe</dt>
        <dd>
          <code>{cree.secrets.mot_de_passe}</code>{" "}
          <button type="button" onClick={() => copier("Mot de passe", cree.secrets.mot_de_passe)}>
            Copier
          </button>
        </dd>
        <dt>Lien de connexion</dt>
        <dd>
          <code>{cree.secrets.lien_connexion}</code>{" "}
          <button type="button" onClick={() => copier("Lien de connexion", cree.secrets.lien_connexion)}>
            Copier
          </button>
        </dd>
      </dl>
      {qrUrl && <img src={qrUrl} alt="QR code du lien de connexion" width={160} height={160} />}
      <div>
        <button type="button" onClick={partager}>
          Partager le lien
        </button>
        <button type="button" onClick={onFermer}>
          Fermer
        </button>
      </div>
    </div>
  );
}

const colonnes = createColumnHelper<CompteProvisionneLecture>();

export function ComptesEquipePage() {
  const [comptes, setComptes] = useState<CompteProvisionneLecture[]>([]);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState<string | null>(null);
  const [creationEnCours, setCreationEnCours] = useState(false);
  const [brouillon, setBrouillon] = useState<CompteProvisionneEcriture>(COMPTE_VIDE);
  const [compteCree, setCompteCree] = useState<CompteProvisionneCreeLecture | null>(null);

  useEffect(() => {
    comptesApi
      .lister()
      .then(setComptes)
      .catch((exc: unknown) =>
        setErreur(exc instanceof ApiError ? exc.message : "Impossible de charger les comptes."),
      )
      .finally(() => setChargement(false));
  }, []);

  function demarrerCreation(): void {
    setCreationEnCours(true);
    setBrouillon(COMPTE_VIDE);
    setErreur(null);
  }

  function annuler(): void {
    setCreationEnCours(false);
  }

  async function enregistrer(): Promise<void> {
    try {
      const cree = await comptesApi.creer(brouillon);
      setComptes((precedents) => [...precedents, cree.compte]);
      setCreationEnCours(false);
      setCompteCree(cree);
      setErreur(null);
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur d'enregistrement.");
    }
  }

  async function basculerStatut(compte: CompteProvisionneLecture): Promise<void> {
    try {
      if (compte.statut === "revoque") {
        await comptesApi.reactiver(compte.id);
        setComptes((precedents) =>
          precedents.map((c) => (c.id === compte.id ? { ...c, statut: "actif", revoque_le: null } : c)),
        );
      } else {
        await comptesApi.revoquer(compte.id);
        setComptes((precedents) =>
          precedents.map((c) =>
            c.id === compte.id ? { ...c, statut: "revoque", revoque_le: new Date().toISOString() } : c,
          ),
        );
      }
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de mise à jour du statut.");
    }
  }

  const colonnesTable = useMemo(
    () => [
      colonnes.accessor("libelle", {
        header: "Libellé",
        cell: (info) => info.getValue() ?? "Compte sans libellé",
      }),
      colonnes.accessor("statut", {
        header: "Statut",
        cell: (info) => LIBELLES_STATUT[info.getValue()],
      }),
      colonnes.accessor("expire_le", {
        header: "Expire le",
        cell: (info) => (info.getValue() ? new Date(info.getValue()!).toLocaleDateString("fr-FR") : "—"),
      }),
      colonnes.display({
        id: "actions",
        header: "Actions",
        cell: (info) => (
          <button type="button" onClick={() => basculerStatut(info.row.original)}>
            {info.row.original.statut === "revoque" ? "Réactiver" : "Révoquer"}
          </button>
        ),
      }),
    ],
    [],
  );

  const table = useReactTable({
    data: comptes,
    columns: colonnesTable,
    getCoreRowModel: getCoreRowModel(),
    getRowId: (compte) => compte.id,
  });

  if (chargement) return <p>Chargement des comptes équipe...</p>;

  return (
    <div className="page-comptes-equipe">
      <div className="page-barre">
        <h2>Comptes équipe</h2>
        <button type="button" onClick={demarrerCreation} disabled={creationEnCours}>
          Nouveau compte
        </button>
      </div>
      {erreur && (
        <p role="alert" className="message-erreur">
          {erreur}
        </p>
      )}
      {compteCree && <PanneauSecretsCompte cree={compteCree} onFermer={() => setCompteCree(null)} />}
      {creationEnCours && (
        <div className="panneau-details">
          <label>
            Libellé (optionnel)
            <input
              aria-label="Libellé"
              placeholder="Ex. Intérimaire quai 3"
              value={brouillon.libelle ?? ""}
              onChange={(e) => setBrouillon((b) => ({ ...b, libelle: e.target.value || null }))}
            />
          </label>
          <label>
            Durée avant expiration
            <select
              aria-label="Durée avant expiration"
              value={brouillon.duree_expiration_jours}
              onChange={(e) =>
                setBrouillon((b) => ({ ...b, duree_expiration_jours: Number(e.target.value) }))
              }
            >
              {DUREES_PRESETS.map((jours) => (
                <option key={jours} value={jours}>
                  {jours} jour{jours > 1 ? "s" : ""}
                </option>
              ))}
            </select>
          </label>
          <button type="button" onClick={enregistrer}>
            Créer
          </button>
          <button type="button" onClick={annuler}>
            Annuler
          </button>
        </div>
      )}
      <table>
        <thead>
          {table.getHeaderGroups().map((groupe) => (
            <tr key={groupe.id}>
              {groupe.headers.map((entete) => (
                <th key={entete.id}>{flexRender(entete.column.columnDef.header, entete.getContext())}</th>
              ))}
            </tr>
          ))}
        </thead>
        <tbody>
          {table.getRowModel().rows.map((ligne) => (
            <tr key={ligne.id}>
              {ligne.getVisibleCells().map((cellule) => (
                <td key={cellule.id}>{flexRender(cellule.column.columnDef.cell, cellule.getContext())}</td>
              ))}
            </tr>
          ))}
          {comptes.length === 0 && (
            <tr>
              <td colSpan={4}>Aucun compte provisionné pour le moment.</td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
