import { expect, test } from "@playwright/test";
import { connecter } from "./helpers.js";

// Parcours manager critique de la phase 36 (DoD) : générer une fiche PDF depuis le web. Le
// téléchargement passe par `api/client.ts::telechargerFichier` (fetch en blob + `<a download>`
// simulé, car un `<a href>` brut ne porterait pas le jeton JWT) — ce test vérifie que ce
// mécanisme déclenche bien un téléchargement réel de navigateur, pas seulement l'appel HTTP
// mocké déjà couvert par `MissionsPage.test.tsx`.
test("télécharge la fiche PDF d'un trajet existant", async ({ page }) => {
  await connecter(page);
  await page.getByRole("link", { name: "Missions" }).click();

  const ligneMission = page.getByRole("row", { name: /Livraison Lyon Sud/ });
  await ligneMission.getByRole("button", { name: "Détails" }).click();

  const premierTrajet = page
    .getByRole("listitem")
    .filter({ has: page.getByRole("button", { name: "Détails" }) })
    .first();
  await premierTrajet.getByRole("button", { name: "Détails" }).click();

  const [telechargement] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: "Télécharger la fiche trajet (PDF)" }).click(),
  ]);

  expect(telechargement.suggestedFilename()).toMatch(/\.pdf$/);
});
