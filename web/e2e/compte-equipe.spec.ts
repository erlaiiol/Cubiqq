import { expect, test } from "@playwright/test";
import { connecter } from "./helpers.js";

// Parcours manager critique de la phase 36 (DoD) : provisionner un compte équipe et récupérer
// ses secrets (identifiant/mot de passe/lien de connexion), affichés une seule fois — voir
// `api/schemas.py::SecretsCompteProvisionneLecture`.
test("provisionne un compte équipe et affiche ses secrets", async ({ page }) => {
  await connecter(page);
  await page.getByRole("link", { name: "Comptes équipe" }).click();
  await expect(page.getByRole("heading", { name: "Comptes équipe" })).toBeVisible();

  await page.getByRole("button", { name: "Nouveau compte" }).click();
  await page.getByLabel("Libellé").fill("Intérimaire E2E");
  await page.getByRole("button", { name: "Créer" }).click();

  await expect(page.getByText(/cubiqq:\/\/lien\//)).toBeVisible();
  await expect(page.getByAltText("QR code du lien de connexion")).toBeVisible();

  await page.getByRole("button", { name: "Fermer" }).click();
  const ligneCompte = page.getByRole("row", { name: /Intérimaire E2E/ });
  await expect(ligneCompte.getByText("Actif")).toBeVisible();

  await ligneCompte.getByRole("button", { name: "Révoquer" }).click();
  await expect(ligneCompte.getByText("Révoqué")).toBeVisible();
});
