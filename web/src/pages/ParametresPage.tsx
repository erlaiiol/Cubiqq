import { useEffect, useRef, useState } from "react";
import { modifierPreferences } from "../api/auth";
import { entrepriseApi } from "../api/entreprise";
import { ApiError } from "../api/client";
import { useAuth } from "../auth/AuthContext";

// Valeurs par défaut du moteur (voir `engine/validation.py::MARGE_SECURITE_CM_DEFAUT`/
// `MARGE_SECURITE_VOLUME_RATIO_DEFAUT`), reprises telles quelles côté web pour l'affichage
// avant personnalisation — même paire de constantes que l'écran Flutter équivalent
// (`parametres_screen.dart`).
const MARGE_CM_DEFAUT = 2.0;
const MARGE_VOLUME_RATIO_DEFAUT = 0.97;

export function ParametresPage() {
  const { utilisateur } = useAuth();
  const [logoUrl, setLogoUrl] = useState<string | null>(null);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState<string | null>(null);
  const [margesPersonnalisees, setMargesPersonnalisees] = useState(
    utilisateur?.marge_cm != null || utilisateur?.marge_volume_ratio != null,
  );
  const [margeCm, setMargeCm] = useState(utilisateur?.marge_cm ?? MARGE_CM_DEFAUT);
  const [margeVolumeRatio, setMargeVolumeRatio] = useState(
    utilisateur?.marge_volume_ratio ?? MARGE_VOLUME_RATIO_DEFAUT,
  );
  const [margesEnCours, setMargesEnCours] = useState(false);
  const [margesMessage, setMargesMessage] = useState<string | null>(null);
  // L'URL `blob:` précédente doit être révoquée dès qu'on la remplace ou qu'on quitte la
  // page — `logoUrl` seul ne suffit pas, sa valeur au moment du cleanup d'un effet est celle
  // capturée à la création de l'effet, pas la plus récente.
  const urlPrecedenteRef = useRef<string | null>(null);

  useEffect(() => {
    entrepriseApi
      .urlLogo()
      .then((url) => {
        urlPrecedenteRef.current = url;
        setLogoUrl(url);
      })
      .catch((exc: unknown) => setErreur(exc instanceof ApiError ? exc.message : "Impossible de charger le logo."))
      .finally(() => setChargement(false));
    return () => {
      if (urlPrecedenteRef.current) URL.revokeObjectURL(urlPrecedenteRef.current);
    };
  }, []);

  async function televerser(fichier: File): Promise<void> {
    try {
      await entrepriseApi.definirLogo(fichier);
      const nouvelleUrl = await entrepriseApi.urlLogo();
      if (urlPrecedenteRef.current) URL.revokeObjectURL(urlPrecedenteRef.current);
      urlPrecedenteRef.current = nouvelleUrl;
      setLogoUrl(nouvelleUrl);
      setErreur(null);
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de téléversement du logo.");
    }
  }

  async function supprimer(): Promise<void> {
    if (!window.confirm("Supprimer le logo de l'entreprise ?")) return;
    try {
      await entrepriseApi.supprimerLogo();
      if (urlPrecedenteRef.current) URL.revokeObjectURL(urlPrecedenteRef.current);
      urlPrecedenteRef.current = null;
      setLogoUrl(null);
      setErreur(null);
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de suppression du logo.");
    }
  }

  async function enregistrerMarges(): Promise<void> {
    setMargesEnCours(true);
    try {
      await modifierPreferences(margesPersonnalisees ? margeCm : null, margesPersonnalisees ? margeVolumeRatio : null);
      setMargesMessage("Préférences enregistrées.");
      setErreur(null);
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur d'enregistrement des préférences.");
    } finally {
      setMargesEnCours(false);
    }
  }

  if (chargement) return <p>Chargement des paramètres...</p>;

  return (
    <div className="page-parametres">
      <div className="page-barre">
        <h2>Paramètres entreprise</h2>
      </div>
      {erreur && (
        <p role="alert" className="message-erreur">
          {erreur}
        </p>
      )}
      <section>
        <h3>Logo</h3>
        <p>Affiché en en-tête des fiches PDF générées (trajet, client).</p>
        {logoUrl ? (
          <img src={logoUrl} alt="Logo de l'entreprise" style={{ maxWidth: 240, maxHeight: 120 }} />
        ) : (
          <p>Aucun logo configuré.</p>
        )}
        <div>
          <input
            aria-label="Choisir un logo"
            type="file"
            accept="image/png,image/jpeg"
            onChange={(e) => {
              const fichier = e.target.files?.[0];
              if (fichier) void televerser(fichier);
              e.target.value = "";
            }}
          />
          {logoUrl && (
            <button type="button" onClick={supprimer}>
              Supprimer le logo
            </button>
          )}
        </div>
      </section>
      <section>
        <h3>Marges de sécurité</h3>
        <p>
          Appliquées par défaut à tout calcul que vous lancez (planification automatique ou ad hoc),
          sauf si le calcul précise sa propre marge.
        </p>
        <label>
          <input
            type="checkbox"
            checked={margesPersonnalisees}
            onChange={(e) => setMargesPersonnalisees(e.target.checked)}
          />{" "}
          Personnaliser (sinon valeurs par défaut du moteur : {MARGE_CM_DEFAUT} cm,{" "}
          {((1 - MARGE_VOLUME_RATIO_DEFAUT) * 100).toFixed(0)} % de marge volume)
        </label>
        {margesPersonnalisees && (
          <div>
            <label>
              Marge de sécurité (cm)
              <input
                aria-label="Marge de sécurité (cm)"
                type="number"
                min={0}
                value={margeCm}
                onChange={(e) => setMargeCm(Number(e.target.value))}
              />
            </label>
            <label>
              Marge volume (%)
              <input
                aria-label="Marge volume (%)"
                type="number"
                min={0}
                max={100}
                value={((1 - margeVolumeRatio) * 100).toFixed(0)}
                onChange={(e) => setMargeVolumeRatio(1 - Number(e.target.value) / 100)}
              />
            </label>
          </div>
        )}
        <button type="button" onClick={enregistrerMarges} disabled={margesEnCours}>
          Enregistrer
        </button>
        {margesMessage && <p>{margesMessage}</p>}
      </section>
    </div>
  );
}
