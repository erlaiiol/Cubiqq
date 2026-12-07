// Recrée et réamorce une base Postgres dédiée aux tests end-to-end (`cubiqq_e2e`), séparée de
// la base de démo commerciale (`cubiqq_demo`, voir Makefile) pour ne jamais perturber une démo
// en cours ailleurs sur la même machine. Exécuté une seule fois avant l'ensemble de la suite
// (voir `playwright.config.ts::globalSetup`) — les specs partagent ensuite cette base, d'où
// `fullyParallel: false` dans la config pour éviter les interférences entre parcours.
import { execSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { DB_NAME, DB_URL, PG_CONTAINER } from "./constantes.js";

// `__dirname` n'existe pas en ESM (`"type": "module"`, voir package.json) — dérivé de
// `import.meta.url` à la place.
const ICI = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(ICI, "..", "..");

function executer(commande: string): void {
  execSync(commande, { cwd: REPO_ROOT, stdio: "inherit", shell: "/bin/bash" });
}

export default function globalSetup(): void {
  executer(`docker exec ${PG_CONTAINER} psql -U cubiqq -d cubiqq -c "DROP DATABASE IF EXISTS ${DB_NAME}"`);
  executer(`docker exec ${PG_CONTAINER} psql -U cubiqq -d cubiqq -c "CREATE DATABASE ${DB_NAME}"`);
  executer(`CUBIQQ_DATABASE_URL=${DB_URL} uv run python -m alembic upgrade head`);
  executer(
    `CUBIQQ_DATABASE_URL=${DB_URL} CUBIQQ_DEMO_EMAIL=e2e@cubiqq.app CUBIQQ_DEMO_MOT_DE_PASSE=e2e12345 ` +
      "uv run python scripts/seed_demo.py",
  );
}
