// Ports/base dédiés aux tests end-to-end — distincts de `DEMO_API_PORT`/`DATA_WEB_DEV_PORT`
// (voir Makefile) pour pouvoir tourner sans conflit à côté d'une démo manuelle en cours.
export const PG_CONTAINER = "cubiqq-postgres-1";
export const DB_NAME = "cubiqq_e2e";
export const DB_URL = `postgresql+psycopg://cubiqq:cubiqq@localhost:5432/${DB_NAME}`;
export const API_PORT = 8010;
export const WEB_PORT = 5190;
export const EMAIL = "e2e@cubiqq.app";
export const MOT_DE_PASSE = "e2e12345";
