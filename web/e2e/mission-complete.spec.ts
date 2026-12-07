import { expect, test } from "@playwright/test";
import { connecter } from "./helpers.js";

// Parcours manager critique de la phase 36 (DoD) : créer une mission complète depuis le web,
// de bout en bout — mission → trajet → tâche — en s'appuyant sur les données déjà présentes
// dans la base de démo (journée/employé/camion, voir `scripts/seed_demo.py`), pas seulement
// des mocks (voir les tests composants `MissionsPage.test.tsx` pour ceux-là).
test("crée une mission, un trajet et une tâche de bout en bout", async ({ page }) => {
  await connecter(page);
  await page.getByRole("link", { name: "Missions" }).click();
  await expect(page.getByRole("heading", { name: "Missions" })).toBeVisible();

  await page.getByRole("button", { name: "Nouvelle mission" }).click();
  await page.getByLabel("Nom").fill("Mission E2E");
  await page.getByRole("checkbox", { name: "Alice Martin" }).check();
  await page.getByRole("button", { name: "Enregistrer" }).click();

  const ligneMission = page.getByRole("row", { name: /Mission E2E/ });
  await expect(ligneMission).toBeVisible();
  await ligneMission.getByRole("button", { name: "Détails" }).click();

  await page.getByRole("button", { name: "+ Trajet" }).click();
  await page.getByLabel("Nom du trajet").fill("Trajet E2E");
  await page.getByRole("button", { name: "Enregistrer" }).click();

  const ligneTrajet = page.getByRole("listitem").filter({ hasText: "Trajet E2E" });
  await expect(ligneTrajet).toBeVisible();
  await ligneTrajet.getByRole("button", { name: "Détails" }).click();

  // Type de tâche par défaut (Chargement) : pas d'arrêt requis, camion déjà présélectionné —
  // suffisant pour vérifier la création sans complexifier le parcours avec un arrêt.
  await page.getByRole("button", { name: "+ Tâche" }).click();
  await page.getByRole("button", { name: "Enregistrer" }).click();

  await expect(page.getByText(/Chargement — camion/)).toBeVisible();
});
