import { useCallback, useEffect, useRef, useState } from "react";
import { calculsApi } from "../api/calculs";
import { blocsApi } from "../api/blocs";
import { camionsApi } from "../api/camions";
import { ApiError } from "../api/client";
import type { Bloc, Calcul, CalculLecture, Camion } from "../api/types";

/** Affiche les deux rendus SVG (vue dessus/arrière) d'un camion pour l'étape sélectionnée —
 * les endpoints exigent le jeton JWT, un `<img src>` brut ne peut donc pas les appeler
 * directement (même contrainte que les fiches PDF, voir `api/client.ts::chargerFichierUrl`). */
function PanneauPlanCamion({ calculId, camionId, camionNom, etapes }: {
  calculId: string;
  camionId: string;
  camionNom: string;
  etapes: { libelle: string }[];
}) {
  const [etape, setEtape] = useState<number | null>(null);
  const [urlDessus, setUrlDessus] = useState<string | null>(null);
  const [urlArriere, setUrlArriere] = useState<string | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const urlsPrecedentesRef = useRef<string[]>([]);

  useEffect(() => {
    let annule = false;
    Promise.all([
      calculsApi.urlVueDessus(calculId, camionId, etape),
      calculsApi.urlVueArriere(calculId, camionId, etape),
    ])
      .then(([dessus, arriere]) => {
        if (annule) {
          URL.revokeObjectURL(dessus);
          URL.revokeObjectURL(arriere);
          return;
        }
        urlsPrecedentesRef.current.forEach((url) => URL.revokeObjectURL(url));
        urlsPrecedentesRef.current = [dessus, arriere];
        setUrlDessus(dessus);
        setUrlArriere(arriere);
      })
      .catch((exc: unknown) => setErreur(exc instanceof ApiError ? exc.message : "Impossible de charger le plan."));
    return () => {
      annule = true;
    };
  }, [calculId, camionId, etape]);

  useEffect(
    () => () => urlsPrecedentesRef.current.forEach((url) => URL.revokeObjectURL(url)),
    [],
  );

  return (
    <div className="panneau-details__section">
      <h4>{camionNom}</h4>
      {etapes.length > 0 && (
        <label>
          Étape :
          <select
            aria-label={`Étape affichée pour ${camionNom}`}
            value={etape ?? ""}
            onChange={(e) => setEtape(e.target.value === "" ? null : Number(e.target.value))}
          >
            <option value="">Chargement complet</option>
            {etapes.map((e, i) => (
              <option key={i} value={i}>
                {e.libelle}
              </option>
            ))}
          </select>
        </label>
      )}
      {erreur && (
        <p role="alert" className="message-erreur">
          {erreur}
        </p>
      )}
      <div className="calcul-vues">
        {urlDessus && <img src={urlDessus} alt={`Vue de dessus — ${camionNom}`} />}
        {urlArriere && <img src={urlArriere} alt={`Vue arrière — ${camionNom}`} />}
      </div>
    </div>
  );
}

function PanneauDetailsCalcul({ calculId }: { calculId: string }) {
  const [calcul, setCalcul] = useState<CalculLecture | null>(null);
  const [camions, setCamions] = useState<Camion[]>([]);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState<string | null>(null);

  const charger = useCallback(() => {
    setChargement(true);
    Promise.all([calculsApi.lire(calculId), camionsApi.lister()])
      .then(([c, cams]) => {
        setCalcul(c);
        setCamions(cams);
      })
      .catch((exc: unknown) =>
        setErreur(exc instanceof ApiError ? exc.message : "Impossible de charger le calcul."),
      )
      .finally(() => setChargement(false));
  }, [calculId]);

  useEffect(() => charger(), [charger]);

  if (chargement) return <p>Chargement du calcul...</p>;
  if (erreur)
    return (
      <p role="alert" className="message-erreur">
        {erreur}
      </p>
    );
  if (!calcul) return null;

  const nomCamion = (id: string): string => camions.find((c) => c.id === id)?.nom ?? id;

  return (
    <div className="panneau-details">
      <ul>
        <li>Statut : {calcul.statut}</li>
        <li>Camions utilisés : {calcul.resultat.camions_utilises.length}</li>
        <li>Blocs non affectés : {calcul.resultat.blocs_non_affectes.length}</li>
      </ul>
      {calcul.resultat.alertes_affectation.length > 0 && (
        <ul>
          {calcul.resultat.alertes_affectation.map((a, i) => (
            <li key={i}>{a}</li>
          ))}
        </ul>
      )}
      {calcul.resultat.camions_utilises.map((camionId) => {
        const plan = calcul.resultat.plans[camionId];
        return (
          <PanneauPlanCamion
            key={camionId}
            calculId={calcul.id}
            camionId={camionId}
            camionNom={nomCamion(camionId)}
            etapes={plan?.etapes ?? []}
          />
        );
      })}
    </div>
  );
}

/** Calcul ad hoc (hors mission) — sélection libre de camions/blocs, voir l'écran Flutter
 * équivalent `calcul_screen.dart` (`_EtatSelection`). La planification automatique d'une
 * mission (onglet Missions) reste le chemin normal une fois qu'une mission existe ; cet
 * onglet couvre le cas où le manager veut juste vérifier une combinaison camion(s)/bloc(s)
 * sans passer par une mission. */
function FormulaireCalculAdHoc({ onLance }: { onLance: (calcul: Calcul) => void }) {
  const [camions, setCamions] = useState<Camion[]>([]);
  const [blocs, setBlocs] = useState<Bloc[]>([]);
  const [camionIds, setCamionIds] = useState<string[]>([]);
  const [blocIds, setBlocIds] = useState<string[]>([]);
  const [chargement, setChargement] = useState(true);
  const [enCours, setEnCours] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([camionsApi.lister(), blocsApi.lister()])
      .then(([cams, bls]) => {
        setCamions(cams);
        setBlocs(bls);
      })
      .catch((exc: unknown) =>
        setErreur(exc instanceof ApiError ? exc.message : "Impossible de charger camions/blocs."),
      )
      .finally(() => setChargement(false));
  }, []);

  function basculer(liste: string[], id: string, definir: (v: string[]) => void): void {
    definir(liste.includes(id) ? liste.filter((v) => v !== id) : [...liste, id]);
  }

  async function lancer(): Promise<void> {
    setEnCours(true);
    try {
      const calcul = await calculsApi.lancer(camionIds, blocIds);
      onLance(calcul);
      setCamionIds([]);
      setBlocIds([]);
      setErreur(null);
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Erreur de lancement du calcul.");
    } finally {
      setEnCours(false);
    }
  }

  if (chargement) return <p>Chargement des camions/blocs...</p>;

  return (
    <div className="panneau-details">
      {erreur && (
        <p role="alert" className="message-erreur">
          {erreur}
        </p>
      )}
      <p>Camions :</p>
      <ul className="editeur-capacites">
        {camions.map((c) => (
          <li key={c.id}>
            <label>
              <input
                type="checkbox"
                checked={camionIds.includes(c.id)}
                onChange={() => basculer(camionIds, c.id, setCamionIds)}
              />{" "}
              {c.nom}
            </label>
          </li>
        ))}
      </ul>
      <p>Blocs :</p>
      <ul className="editeur-capacites">
        {blocs.map((b) => (
          <li key={b.id}>
            <label>
              <input
                type="checkbox"
                checked={blocIds.includes(b.id)}
                onChange={() => basculer(blocIds, b.id, setBlocIds)}
              />{" "}
              {b.identifiant} · {b.destination}
            </label>
          </li>
        ))}
      </ul>
      <button type="button" onClick={lancer} disabled={enCours || camionIds.length === 0 || blocIds.length === 0}>
        Lancer le calcul
      </button>
    </div>
  );
}

export function CalculsPage() {
  const [calculs, setCalculs] = useState<Calcul[]>([]);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState<string | null>(null);
  const [calculSelectionne, setCalculSelectionne] = useState<string | null>(null);
  const [formulaireOuvert, setFormulaireOuvert] = useState(false);

  useEffect(() => {
    calculsApi
      .lister()
      .then(setCalculs)
      .catch((exc: unknown) =>
        setErreur(exc instanceof ApiError ? exc.message : "Impossible de charger les calculs."),
      )
      .finally(() => setChargement(false));
  }, []);

  function calculLance(calcul: Calcul): void {
    setCalculs((precedents) => [calcul, ...precedents]);
    setFormulaireOuvert(false);
    setCalculSelectionne(calcul.id);
  }

  if (chargement) return <p>Chargement des calculs...</p>;

  return (
    <div className="page-calculs">
      <div className="page-barre">
        <h2>Calculs</h2>
        <button type="button" onClick={() => setFormulaireOuvert((v) => !v)}>
          {formulaireOuvert ? "Annuler" : "Nouveau calcul (ad hoc)"}
        </button>
      </div>
      {erreur && (
        <p role="alert" className="message-erreur">
          {erreur}
        </p>
      )}
      {formulaireOuvert && <FormulaireCalculAdHoc onLance={calculLance} />}
      <table>
        <thead>
          <tr>
            <th>Date</th>
            <th>Statut</th>
            <th>Origine</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          {calculs.map((calcul) => (
            <tr key={calcul.id}>
              <td>{new Date(calcul.cree_le).toLocaleString("fr-FR")}</td>
              <td>{calcul.statut}</td>
              <td>{calcul.mission_id ? "Mission" : "Ad hoc"}</td>
              <td>
                <button
                  type="button"
                  onClick={() => setCalculSelectionne((precedent) => (precedent === calcul.id ? null : calcul.id))}
                >
                  {calculSelectionne === calcul.id ? "Fermer" : "Voir le plan"}
                </button>
              </td>
            </tr>
          ))}
          {calculs.length === 0 && (
            <tr>
              <td colSpan={4}>Aucun calcul pour l'instant.</td>
            </tr>
          )}
        </tbody>
      </table>
      {calculSelectionne && <PanneauDetailsCalcul calculId={calculSelectionne} />}
    </div>
  );
}
