# Cubiqq — App web manager

Client React/TypeScript pour le responsable logistique (voir
[docs/phase/phase-35-app-web-fondations.md](../docs/phase/phase-35-app-web-fondations.md)) —
consomme la même API FastAPI que l'app Flutter (`app/`), aucune brique backend dédiée.

## Développement

Depuis la racine du dépôt (pas ce répertoire) :

```
make web-install   # dépendances npm
make web-dev       # API (reload) + web, sans l'app mobile
make dev-full      # API + web + app mobile Flutter
make web-test      # tests (Vitest + Testing Library)
make web-build     # build de production (web/dist)
```

`VITE_API_BASE_URL` pointe vers l'API (voir `.env.example`) ; sans elle, `http://localhost:8000`
par défaut.
