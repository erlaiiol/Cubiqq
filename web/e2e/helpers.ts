import type { Page } from "@playwright/test";
import { EMAIL, MOT_DE_PASSE } from "./constantes.js";

export async function connecter(page: Page): Promise<void> {
  await page.goto("/connexion");
  await page.getByLabel("Email").fill(EMAIL);
  await page.getByLabel("Mot de passe").fill(MOT_DE_PASSE);
  await page.getByRole("button", { name: "Se connecter" }).click();
  await page.waitForURL("**/camions");
}
