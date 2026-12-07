import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";
import "@testing-library/jest-dom/vitest";

// Cleanup automatique de `@testing-library/react` non déclenché sans `test.globals` (voir
// vite.config.ts, laissé à false pour ne pas polluer le scope global de `describe`/`it`
// entre fichiers) — explicite ici à la place.
afterEach(() => {
  cleanup();
});

// jsdom n'implémente ni `URL.createObjectURL` ni `URL.revokeObjectURL` (voir
// `api/client.ts::chargerFichierUrl`, utilisé par le logo entreprise et les vues de calcul) —
// sans ce stub, tout composant qui les appelle directement (hors du client HTTP mocké dans les
// tests) lève une `TypeError` en environnement de test.
if (typeof URL.createObjectURL !== "function") {
  URL.createObjectURL = () => "blob:mock-url";
}
if (typeof URL.revokeObjectURL !== "function") {
  URL.revokeObjectURL = () => undefined;
}
