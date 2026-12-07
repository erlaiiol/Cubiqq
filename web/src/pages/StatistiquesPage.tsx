import { useCallback, useEffect, useState } from "react";
import { statistiquesApi } from "../api/statistiques";
import { ApiError } from "../api/client";
import type { StatistiquesComptables } from "../api/types";

function formaterPourcentage(ratio: number): string {
  return `${(ratio * 100).toFixed(0)} %`;
}

function ilYA30Jours(): string {
  const date = new Date();
  date.setDate(date.getDate() - 30);
  return date.toISOString().slice(0, 10);
}

function aujourdhui(): string {
  return new Date().toISOString().slice(0, 10);
}

export function StatistiquesPage() {
  const [debut, setDebut] = useState(ilYA30Jours());
  const [fin, setFin] = useState(aujourdhui());
  const [statistiques, setStatistiques] = useState<StatistiquesComptables | null>(null);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState<string | null>(null);

  const charger = useCallback((debutRequete: string, finRequete: string) => {
    setChargement(true);
    statistiquesApi
      .comptabilite(debutRequete, finRequete)
      .then(setStatistiques)
      .catch((exc: unknown) =>
        setErreur(exc instanceof ApiError ? exc.message : "Impossible de charger les statistiques."),
      )
      .finally(() => setChargement(false));
  }, []);

  useEffect(() => charger(debut, fin), [charger, debut, fin]);

  return (
    <div className="page-statistiques">
      <div className="page-barre">
        <h2>Statistiques</h2>
        <div>
          <label>
            Du{" "}
            <input aria-label="Début de la période" type="date" value={debut} onChange={(e) => setDebut(e.target.value)} />
          </label>
          <label>
            au{" "}
            <input aria-label="Fin de la période" type="date" value={fin} onChange={(e) => setFin(e.target.value)} />
          </label>
        </div>
      </div>
      {erreur && (
        <p role="alert" className="message-erreur">
          {erreur}
        </p>
      )}
      {chargement && <p>Chargement des statistiques...</p>}
      {!chargement && statistiques && (
        <>
          <section>
            <h3>Par journée</h3>
            <table>
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Missions</th>
                  <th>Valeur (€)</th>
                  <th>Poids (kg)</th>
                </tr>
              </thead>
              <tbody>
                {statistiques.par_journee.map((s) => (
                  <tr key={s.date}>
                    <td>{new Date(s.date).toLocaleDateString("fr-FR")}</td>
                    <td>{s.nb_missions}</td>
                    <td>{s.valeur_totale_eur.toFixed(2)}</td>
                    <td>{s.poids_total_kg.toFixed(0)}</td>
                  </tr>
                ))}
                {statistiques.par_journee.length === 0 && (
                  <tr>
                    <td colSpan={4}>Aucune donnée sur cette période.</td>
                  </tr>
                )}
              </tbody>
            </table>
          </section>
          <section>
            <h3>Par camion</h3>
            <table>
              <thead>
                <tr>
                  <th>Camion</th>
                  <th>Étapes</th>
                  <th>Remplissage poids moyen</th>
                  <th>Remplissage volume moyen</th>
                </tr>
              </thead>
              <tbody>
                {statistiques.par_camion.map((s) => (
                  <tr key={s.camion_id}>
                    <td>{s.camion_nom}</td>
                    <td>{s.nb_etapes}</td>
                    <td>{formaterPourcentage(s.taux_remplissage_poids_moyen)}</td>
                    <td>{formaterPourcentage(s.taux_remplissage_volume_moyen)}</td>
                  </tr>
                ))}
                {statistiques.par_camion.length === 0 && (
                  <tr>
                    <td colSpan={4}>Aucune donnée sur cette période.</td>
                  </tr>
                )}
              </tbody>
            </table>
          </section>
        </>
      )}
    </div>
  );
}
