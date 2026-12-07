# Makefile Cubiqq — voir docs/phase/phase-5-application-mobile.md pour le contexte de
# l'architecture (API FastAPI + PostgreSQL + app Flutter), et
# docs/phase/phase-35-app-web-fondations.md pour l'app web manager (React/TypeScript,
# web/) qui vient s'ajouter à terme.
#
# Cibles principales : dev, prod, demo, demo-down, demo-android, demo-android-down,
# android-bundle, ios-bundle. Cibles web (phase 35+, inertes tant que web/ n'existe pas —
# voir la section "App web") : web-install, web-dev, web-build, web-test, dev-full.
# Démo commerciale/interface de test manuel (phase 39, voir
# docs/phase/phase-39-demo-virtuelle-commerciale.md) : demo-commerciale.
# `make help` liste tout.

SHELL := /bin/bash

# --- Configuration -----------------------------------------------------------------------

APP_DIR        := app
PG_CONTAINER   := cubiqq-postgres-1

DEV_DB_NAME    := cubiqq
DEMO_DB_NAME   := cubiqq_demo
DEMO_DB_URL    := postgresql+psycopg://cubiqq:cubiqq@localhost:5432/$(DEMO_DB_NAME)

DEV_API_PORT   := 8000
DEMO_API_PORT  := 8001
DEV_WEB_PORT   := 5757
DEMO_WEB_PORT  := 5758

# App web manager (React/TypeScript, voir docs/phase/phase-35-app-web-fondations.md) —
# préfixée `DATA_WEB_` (et non `WEB_`) pour ne pas se confondre avec DEV_WEB_PORT/
# DEMO_WEB_PORT ci-dessus, qui sont le port de l'app *Flutter* quand elle tourne comme
# cible web (`FLUTTER_DEVICE=chrome`) — deux choses différentes qui partagent le mot
# "web". Port par défaut de Vite (5173), inchangé pour rester prévisible.
DATA_WEB_DIR      := web
DATA_WEB_DEV_PORT := 5173

# Démo commerciale (phase 39, voir docs/phase/phase-39-demo-virtuelle-commerciale.md) : la page
# de pilotage pilote la même base/API de démo que `demo` (DEMO_DB_NAME/DEMO_API_PORT), mais lance
# le web manager et l'app mobile sur des ports dédiés (ni DATA_WEB_DEV_PORT/DEV_WEB_PORT ni
# DEMO_WEB_PORT ci-dessus, pour rester lançable en parallèle d'un `dev-full`/`demo` sans conflit
# de port), plus un port pour la page de pilotage elle-même (`demo-commerciale/`, servie par
# `scripts/demo_commerciale_server.py`).
DEMO_COMMERCIALE_WEB_MANAGER_PORT := 5759
DEMO_COMMERCIALE_MOBILE_PORT      := 5760
DEMO_COMMERCIALE_PILOTE_PORT      := 5761

DEMO_EMAIL     := demo@cubiqq.app
DEMO_PASSWORD  := demo12345

# Compte démo distinct, rôle EMPLOYE (voir scripts/seed_demo.py) — utilisé uniquement par
# demo-android/demo-android-tethered pour refléter le périmètre restreint de l'app mobile
# depuis la phase 37 (recentrage worker) ; make demo/dev-full continuent d'utiliser le compte
# manager ci-dessus, inchangé (dont la future démo commerciale, phase 39, qui pilote le web
# manager avec ce compte).
DEMO_ANDROID_EMAIL    := demo.employe@cubiqq.app
DEMO_ANDROID_PASSWORD := demo12345

# Démo installée comme véritable app sur un téléphone Android branché en USB (voir cible
# demo-android) — état de l'API démo persistante gardé ici (arrêtée par demo-android-down),
# jamais versionné (voir .gitignore).
DEMO_ANDROID_RUNTIME_DIR := .demo-android
DEMO_ANDROID_PID_FILE    := $(DEMO_ANDROID_RUNTIME_DIR)/api.pid
DEMO_ANDROID_LOG_FILE    := $(DEMO_ANDROID_RUNTIME_DIR)/api.log
ANDROID_APP_ID           := com.cubiqq.cubiqq
ANDROID_APK_PATH         := $(APP_DIR)/build/app/outputs/flutter-apk/app-release.apk

# Cible Flutter par défaut — surchageable : `make dev FLUTTER_DEVICE=macos`.
FLUTTER_DEVICE ?= chrome

.DEFAULT_GOAL := help
.PHONY: help install db-up db-down migrate purger-corbeille dev prod android-bundle ios-bundle demo demo-down demo-android demo-android-tethered demo-android-down clean web-install web-dev web-build web-test web-test-e2e dev-full demo-commerciale

help: ## Affiche cette aide
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

# --- Environnement -------------------------------------------------------------------------

install: ## Installe les dépendances Python (uv), Flutter (pub) et, si présente, l'app web (npm)
	uv sync --extra dev
	cd $(APP_DIR) && flutter pub get
	@if [ -d $(DATA_WEB_DIR) ]; then \
		echo "==> Dépendances de l'app web manager ($(DATA_WEB_DIR)/, npm install)."; \
		cd $(DATA_WEB_DIR) && npm install; \
	else \
		echo "==> $(DATA_WEB_DIR)/ absent — app web manager pas encore initialisée" \
			"(voir docs/phase/phase-35-app-web-fondations.md), étape ignorée."; \
	fi

db-up: ## Démarre PostgreSQL (docker compose) et attend qu'il soit prêt
	docker compose up -d postgres
	@until docker exec $(PG_CONTAINER) pg_isready -U cubiqq >/dev/null 2>&1; do sleep 1; done

db-down: ## Arrête PostgreSQL (le volume de données de dev est conservé)
	docker compose down

migrate: db-up ## Applique les migrations Alembic sur la base de développement
	uv run python -m alembic upgrade head

purger-corbeille: db-up ## Supprime définitivement les ressources en corbeille depuis plus de 7 jours (jamais automatique, voir phase 6)
	uv run python scripts/purger_corbeille.py

# --- Dev / Prod locales ----------------------------------------------------------------

dev: db-up migrate ## Lance la stack de dev : API avec rechargement à chaud + app Flutter
	@echo "==> API (reload) sur http://localhost:$(DEV_API_PORT) — app Flutter sur '$(FLUTTER_DEVICE)'"
	@bash -c '\
		set -e; \
		trap "kill 0" EXIT INT TERM; \
		uv run uvicorn api.main:app --reload --port $(DEV_API_PORT) & \
		sleep 1; \
		cd $(APP_DIR) && flutter run -d $(FLUTTER_DEVICE) --web-port $(DEV_WEB_PORT) \
			--dart-define=API_BASE_URL=http://localhost:$(DEV_API_PORT) \
	'

prod: db-up migrate ## Lance une version "prod" locale : API sans reload (2 workers) + Flutter en release
	@echo "NOTE : ceci est une préproduction locale (voir Makefile) — un vrai déploiement (secrets," \
		"hébergement, build signé) reste hors périmètre de cette cible."
	@echo "==> API (prod) sur http://localhost:$(DEV_API_PORT) — app Flutter (release) sur '$(FLUTTER_DEVICE)'"
	@bash -c '\
		set -e; \
		trap "kill 0" EXIT INT TERM; \
		uv run uvicorn api.main:app --port $(DEV_API_PORT) --workers 2 & \
		sleep 1; \
		cd $(APP_DIR) && flutter run -d $(FLUTTER_DEVICE) --release --web-port $(DEV_WEB_PORT) \
			--dart-define=API_BASE_URL=http://localhost:$(DEV_API_PORT) \
	'

# --- App web manager (React/TypeScript, voir docs/phase/phase-35-app-web-fondations.md) --
#
# Cibles posées par avance, avant que web/ existe — le jour où la phase 35 initialise
# web/, elles fonctionnent sans qu'il soit nécessaire de retoucher la structure de base du
# Makefile. Objectif explicite : garder une simulation testable dans autant de
# configurations de code/déploiement que possible au fur et à mesure que chaque brique
# arrive — aujourd'hui "API seule" (dev/prod) et "API + mobile" (dev/prod), demain aussi
# "API + web manager" (web-dev, pour itérer vite sur le web sans attendre Flutter) et
# "API + web manager + mobile" (dev-full, la simulation la plus proche du produit final à
# trois clients, voir docs/roadmap.md phases 34-37).
#
# Chaque cible vérifie explicitement la présence de web/ et échoue avec un message clair
# si elle est absente (`fail loud, fail explicit`, voir development-rules.md) plutôt que
# de planter silencieusement ou de faire semblant de réussir — et surtout, aucune de ces
# cibles n'est appelée par `dev`/`prod`/`demo` : leur comportement actuel (API + mobile
# uniquement) ne change pas tant qu'on ne demande pas explicitement une cible web.
#
# Suppose `npm` comme gestionnaire de paquets du futur web/ (à ajuster si la phase 35
# choisit pnpm/yarn) et un serveur de dev Vite (`npm run dev -- --port <port>`,
# `VITE_API_BASE_URL` comme variable d'environnement du client HTTP web, à faire
# correspondre au code réel de web/ une fois écrit).

define verifier_web_dir
	@test -d $(DATA_WEB_DIR) || { \
		echo "$(DATA_WEB_DIR)/ absent — app web manager pas encore codée" \
			"(voir docs/phase/phase-35-app-web-fondations.md)." >&2; \
		exit 1; \
	}
endef

web-install: ## Installe les dépendances npm de l'app web manager (web/, phase 35+)
	$(call verifier_web_dir)
	cd $(DATA_WEB_DIR) && npm install

web-dev: db-up migrate ## Lance API (reload) + app web manager en dev, sans l'app mobile — itération rapide (phase 35+)
	$(call verifier_web_dir)
	@echo "==> API (reload) sur http://localhost:$(DEV_API_PORT) — app web manager sur http://localhost:$(DATA_WEB_DEV_PORT)"
	@bash -c '\
		set -e; \
		trap "kill 0" EXIT INT TERM; \
		uv run uvicorn api.main:app --reload --port $(DEV_API_PORT) & \
		sleep 1; \
		cd $(DATA_WEB_DIR) && VITE_API_BASE_URL=http://localhost:$(DEV_API_PORT) npm run dev -- --port $(DATA_WEB_DEV_PORT) \
	'

web-build: ## Compile l'app web manager pour la production (web/dist, phase 35+)
	$(call verifier_web_dir)
	cd $(DATA_WEB_DIR) && npm run build

web-test: ## Lance les tests de l'app web manager (web/, phase 35+)
	$(call verifier_web_dir)
	cd $(DATA_WEB_DIR) && npm test

web-test-e2e: db-up ## Lance les tests end-to-end Playwright de l'app web manager, contre une base dédiée réamorcée (web/e2e, phase 36)
	$(call verifier_web_dir)
	cd $(DATA_WEB_DIR) && npm run test:e2e

dev-full: db-up migrate ## Lance la stack complète en dev : API (reload) + app web manager + app mobile Flutter (phase 35+)
	$(call verifier_web_dir)
	@echo "==> API (reload) sur http://localhost:$(DEV_API_PORT) — web manager sur http://localhost:$(DATA_WEB_DEV_PORT) — app Flutter sur '$(FLUTTER_DEVICE)'"
	@bash -c '\
		set -e; \
		trap "kill 0" EXIT INT TERM; \
		uv run uvicorn api.main:app --reload --port $(DEV_API_PORT) & \
		sleep 1; \
		(cd $(DATA_WEB_DIR) && VITE_API_BASE_URL=http://localhost:$(DEV_API_PORT) npm run dev -- --port $(DATA_WEB_DEV_PORT)) & \
		cd $(APP_DIR) && flutter run -d $(FLUTTER_DEVICE) --web-port $(DEV_WEB_PORT) \
			--dart-define=API_BASE_URL=http://localhost:$(DEV_API_PORT) \
	'

# --- Artefacts mobiles -----------------------------------------------------------------

android-bundle: ## Compile l'App Bundle Android (.aab) — build/app/outputs/bundle/release/
	@echo "NOTE : signé avec la clé de debug par défaut ; une vraie publication sur le Play Store" \
		"nécessite de configurer un keystore de release (voir android/key.properties)."
	cd $(APP_DIR) && flutter build appbundle --release

ios-bundle: ## Compile l'archive iOS (.ipa) si un profil de signature est disponible — build/ios/ipa/
	@echo "NOTE : nécessite une identité de signature Apple valide (compte développeur, profil de" \
		"provisionnement) ; échoue proprement sinon — voir la sortie de flutter/xcodebuild ci-dessous."
	cd $(APP_DIR) && flutter build ipa --release

# --- Démo -------------------------------------------------------------------------------

demo: db-up ## Lance une démo isolée (base + compte + données dédiés) avec connexion en un clic
	@docker exec $(PG_CONTAINER) psql -U cubiqq -d $(DEV_DB_NAME) -tc \
		"SELECT 1 FROM pg_database WHERE datname = '$(DEMO_DB_NAME)'" | grep -q 1 || \
		docker exec $(PG_CONTAINER) psql -U cubiqq -d $(DEV_DB_NAME) -c "CREATE DATABASE $(DEMO_DB_NAME)"
	CUBIQQ_DATABASE_URL=$(DEMO_DB_URL) uv run python -m alembic upgrade head
	CUBIQQ_DATABASE_URL=$(DEMO_DB_URL) \
		CUBIQQ_DEMO_EMAIL=$(DEMO_EMAIL) \
		CUBIQQ_DEMO_MOT_DE_PASSE=$(DEMO_PASSWORD) \
		uv run python scripts/seed_demo.py
	@echo "==> API démo sur http://localhost:$(DEMO_API_PORT) — app Flutter sur '$(FLUTTER_DEVICE)'"
	@echo "    Compte démo : $(DEMO_EMAIL) / $(DEMO_PASSWORD) (bouton de connexion en un clic sur l'écran de connexion)"
	@bash -c '\
		set -e; \
		trap "kill 0" EXIT INT TERM; \
		CUBIQQ_DATABASE_URL=$(DEMO_DB_URL) uv run uvicorn api.main:app --port $(DEMO_API_PORT) & \
		sleep 1; \
		cd $(APP_DIR) && flutter run -d $(FLUTTER_DEVICE) --web-port $(DEMO_WEB_PORT) \
			--dart-define=API_BASE_URL=http://localhost:$(DEMO_API_PORT) \
			--dart-define=DEMO_EMAIL=$(DEMO_EMAIL) \
			--dart-define=DEMO_MOT_DE_PASSE=$(DEMO_PASSWORD) \
	'

demo-down: ## Arrête la démo et supprime intégralement sa base de données
	-pkill -f "uvicorn api.main:app --port $(DEMO_API_PORT)" 2>/dev/null
	docker exec $(PG_CONTAINER) psql -U cubiqq -d $(DEV_DB_NAME) -c \
		"DROP DATABASE IF EXISTS $(DEMO_DB_NAME)"
	@echo "==> Base de démo '$(DEMO_DB_NAME)' supprimée."

# --- Démo commerciale (page de pilotage à stack réelle, phase 39) -----------------------------
#
# Voir docs/phase/phase-39-demo-virtuelle-commerciale.md : surplombe la vraie stack (API + base
# de démo, web manager, app mobile Flutter en cible web) avec une page de narration/navigation
# plutôt que de simuler quoi que ce soit — sert la démo commerciale et, en complément des suites
# pytest/flutter test/vitest, de vérification manuelle bout en bout après un changement de code.
#
# Composition plutôt que duplication de logique métier : réutilise la base/API de `demo`
# (DEMO_DB_NAME/DEMO_API_PORT/DEMO_EMAIL/DEMO_PASSWORD), ajoute le web manager (`web-dev`) et
# l'app Flutter en device `web-server` (pas `chrome`, pour rester embarquable en `<iframe>`, à la
# différence de `dev`/`demo`) sur des ports dédiés, et la page de pilotage elle-même
# (`demo-commerciale/`, servie par `scripts/demo_commerciale_server.py`, qui expose aussi le
# point d'entrée de réinitialisation local `POST /reset` derrière le bouton "Recommencer" — jamais
# une route de l'API produit réelle).
#
# L'app Flutter tourne ici avec `--release` (pas le mode debug par défaut de `dev`/`demo`) :
# constaté à l'usage, le compilateur incrémental (DDC/DWDS) du mode debug ne sert la première
# page qu'après plusieurs minutes de compilation à froid quand l'app est ouverte par un navigateur
# tiers (notre `<iframe>`) plutôt que par le navigateur que `flutter run` lance lui-même — inutilisable
# devant un prospect. `--release` compile une fois (dart2js) puis sert un bundle statique, chargé
# immédiatement ensuite.
#
# Le web manager reçoit ici `VITE_DEMO_EMAIL`/`VITE_DEMO_MOT_DE_PASSE` (voir
# `web/src/pages/LoginPage.tsx`) : un bouton "Découvrir avec le compte démo" apparaît sur l'écran
# de connexion pour se connecter en un clic avec le compte manager de démo, sans ressaisir
# d'identifiants à chaque réinitialisation — même principe que le bouton équivalent côté mobile
# (`app/lib/screens/login_screen.dart`, `DEMO_EMAIL`/`DEMO_MOT_DE_PASSE`). Absent en dev/prod
# (`web-dev`/`dev-full` ne définissent pas ces variables).
demo-commerciale: db-up ## Démo commerciale/interface de test manuel : API+base démo, web manager, app mobile (web-server), page de pilotage
	$(call verifier_web_dir)
	@bash -c '\
		set -e; \
		if docker exec $(PG_CONTAINER) psql -U cubiqq -d $(DEV_DB_NAME) -tc \
			"SELECT 1 FROM pg_database WHERE datname = '"'"'$(DEMO_DB_NAME)'"'"'" | grep -q 1; then \
			deja_existante=1; \
		else \
			deja_existante=0; \
			docker exec $(PG_CONTAINER) psql -U cubiqq -d $(DEV_DB_NAME) -c "CREATE DATABASE $(DEMO_DB_NAME)"; \
		fi; \
		CUBIQQ_DATABASE_URL=$(DEMO_DB_URL) uv run python -m alembic upgrade head; \
		if [ "$$deja_existante" = "0" ]; then \
			echo "==> Nouvelle base de démo — peuplement initial (scripts/seed_demo.py)."; \
			CUBIQQ_DATABASE_URL=$(DEMO_DB_URL) \
				CUBIQQ_DEMO_EMAIL=$(DEMO_EMAIL) \
				CUBIQQ_DEMO_MOT_DE_PASSE=$(DEMO_PASSWORD) \
				uv run python scripts/seed_demo.py; \
		else \
			echo "==> Base de démo déjà existante — conservée telle quelle (pas de re-seed). Utilisez" ; \
			echo "    le bouton \"Recommencer\" de la page de pilotage, ou \"make demo-down\" avant, pour" ; \
			echo "    repartir de données fraîches."; \
		fi \
	'
	@echo "==> Page de pilotage sur http://localhost:$(DEMO_COMMERCIALE_PILOTE_PORT)"
	@echo "    (API démo sur $(DEMO_API_PORT), web manager sur $(DEMO_COMMERCIALE_WEB_MANAGER_PORT)," \
		"app mobile sur $(DEMO_COMMERCIALE_MOBILE_PORT))."
	@bash -c '\
		set -e; \
		trap "kill 0" EXIT INT TERM; \
		CUBIQQ_DATABASE_URL=$(DEMO_DB_URL) uv run uvicorn api.main:app --port $(DEMO_API_PORT) & \
		sleep 1; \
		(cd $(DATA_WEB_DIR) && VITE_API_BASE_URL=http://localhost:$(DEMO_API_PORT) \
			VITE_DEMO_EMAIL=$(DEMO_EMAIL) VITE_DEMO_MOT_DE_PASSE=$(DEMO_PASSWORD) \
			npm run dev -- --port $(DEMO_COMMERCIALE_WEB_MANAGER_PORT)) & \
		(cd $(APP_DIR) && flutter run -d web-server --release --web-port $(DEMO_COMMERCIALE_MOBILE_PORT) \
			--dart-define=API_BASE_URL=http://localhost:$(DEMO_API_PORT)) & \
		CUBIQQ_DATABASE_URL=$(DEMO_DB_URL) \
			CUBIQQ_DEMO_EMAIL=$(DEMO_EMAIL) \
			CUBIQQ_DEMO_MOT_DE_PASSE=$(DEMO_PASSWORD) \
			DEMO_COMMERCIALE_PILOTE_PORT=$(DEMO_COMMERCIALE_PILOTE_PORT) \
			DEMO_COMMERCIALE_API_URL=http://localhost:$(DEMO_API_PORT) \
			DEMO_COMMERCIALE_WEB_MANAGER_URL=http://localhost:$(DEMO_COMMERCIALE_WEB_MANAGER_PORT) \
			DEMO_COMMERCIALE_MOBILE_URL=http://localhost:$(DEMO_COMMERCIALE_MOBILE_PORT) \
			DEMO_COMMERCIALE_DEMO_EMAIL=$(DEMO_EMAIL) \
			DEMO_COMMERCIALE_DEMO_MOT_DE_PASSE=$(DEMO_PASSWORD) \
			uv run python scripts/demo_commerciale_server.py \
	'

# --- Démo sur téléphone Android branché en USB ------------------------------------------
#
# `demo-android` embarque les données de démo *dans l'apk* (voir scripts/exporter_demo_locale.py
# et app/lib/api/local_demo_http_client.dart) : l'API/la base ne servent qu'à générer cet
# instantané au moment du build, l'app installée sur le téléphone n'a plus besoin d'aucun
# réseau ensuite — pas de wifi, pas de câble une fois l'app lancée, pas de dépendance à ce que
# le Mac reste allumé/éveillé pendant la démo. C'est la cible à utiser pour une démo terrain.
#
# `demo-android-tethered` est l'ancienne approche (app installée mais reliée en direct à l'API
# qui tourne sur le Mac, via `adb reverse`) — gardée en secours (ex. tester un vrai calcul du
# moteur CP-SAT sur le téléphone), mais fragile hors d'un poste de travail (câble qui bouge,
# Mac qui s'endort) : `demo-android` est le choix par défaut pour présenter à un client.
#
# Ajouter/modifier des blocs, camions, missions, etc. en direct depuis le téléphone fonctionne
# nativement dans les deux cas (LocalDemoHttpClient les garde en mémoire le temps de la
# session ; l'API tournant sur le Mac pour la variante tethered) — aucune cible dédiée requise.

demo-android: db-up ## Installe la démo sur un téléphone Android en USB, données embarquées dans l'apk (aucun réseau requis ensuite)
	@command -v adb >/dev/null 2>&1 || { \
		echo "adb introuvable — installer les Android platform-tools (voir app/android)." >&2; exit 1; }
	@adb get-state >/dev/null 2>&1 || { \
		echo "Aucun téléphone détecté par adb — brancher le téléphone en USB, activer le" >&2; \
		echo "débogage USB, autoriser cet ordinateur sur le téléphone, puis relancer." >&2; exit 1; }
	@bash -c '\
		set -e; \
		if docker exec $(PG_CONTAINER) psql -U cubiqq -d $(DEV_DB_NAME) -tc \
			"SELECT 1 FROM pg_database WHERE datname = '"'"'$(DEMO_DB_NAME)'"'"'" | grep -q 1; then \
			deja_existante=1; \
		else \
			deja_existante=0; \
			docker exec $(PG_CONTAINER) psql -U cubiqq -d $(DEV_DB_NAME) -c "CREATE DATABASE $(DEMO_DB_NAME)"; \
		fi; \
		CUBIQQ_DATABASE_URL=$(DEMO_DB_URL) uv run python -m alembic upgrade head; \
		if [ "$$deja_existante" = "0" ]; then \
			echo "==> Nouvelle base de démo — peuplement initial (scripts/seed_demo.py)."; \
			CUBIQQ_DATABASE_URL=$(DEMO_DB_URL) \
				CUBIQQ_DEMO_EMAIL=$(DEMO_EMAIL) \
				CUBIQQ_DEMO_MOT_DE_PASSE=$(DEMO_PASSWORD) \
				uv run python scripts/seed_demo.py; \
		fi; \
		CUBIQQ_DATABASE_URL=$(DEMO_DB_URL) uv run python scripts/assurer_compte_demo_android.py; \
		echo "==> Démarrage temporaire de l'\''API démo (le temps de l'\''export, port $(DEMO_API_PORT))."; \
		CUBIQQ_DATABASE_URL=$(DEMO_DB_URL) uv run uvicorn api.main:app --port $(DEMO_API_PORT) \
			> $(DEMO_ANDROID_LOG_FILE) 2>&1 & \
		api_pid=$$!; \
		trap "kill $$api_pid 2>/dev/null || true" EXIT; \
		i=0; while [ $$i -lt 20 ]; do curl -sf http://localhost:$(DEMO_API_PORT)/docs >/dev/null 2>&1 && break; i=$$((i+1)); sleep 0.5; done; \
		echo "==> Export des données de démo vers app/assets/demo_locale/."; \
		CUBIQQ_API_URL=http://localhost:$(DEMO_API_PORT) \
			CUBIQQ_DEMO_EMAIL=$(DEMO_ANDROID_EMAIL) \
			CUBIQQ_DEMO_MOT_DE_PASSE=$(DEMO_ANDROID_PASSWORD) \
			uv run python scripts/exporter_demo_locale.py \
	'
	@echo "==> Compilation de l'APK release, données embarquées."
	cd $(APP_DIR) && flutter build apk --release \
		--dart-define=MODE_LOCAL=true \
		--dart-define=DEMO_EMAIL=$(DEMO_ANDROID_EMAIL) \
		--dart-define=DEMO_MOT_DE_PASSE=$(DEMO_ANDROID_PASSWORD)
	@echo "==> Installation sur le téléphone (adb install)."
	adb install -r $(ANDROID_APK_PATH)
	adb shell monkey -p $(ANDROID_APP_ID) -c android.intent.category.LAUNCHER 1 >/dev/null
	@echo "==> App installée et lancée sur le téléphone — aucun réseau nécessaire pour la démo."
	@echo "    Compte démo (rôle employé, périmètre worker) : $(DEMO_ANDROID_EMAIL) / $(DEMO_ANDROID_PASSWORD) (bouton de connexion en un clic)."
	@echo "    Câble/wifi non requis une fois l'app lancée. Pour rafraîchir les données embarquées"
	@echo "    (après avoir modifié la base de démo) : relancer 'make demo-android'."

demo-android-tethered: db-up ## Variante reliée en direct à l'API sur le Mac (adb reverse) — voir demo-android pour la version recommandée
	@command -v adb >/dev/null 2>&1 || { \
		echo "adb introuvable — installer les Android platform-tools (voir app/android)." >&2; exit 1; }
	@adb get-state >/dev/null 2>&1 || { \
		echo "Aucun téléphone détecté par adb — brancher le téléphone en USB, activer le" >&2; \
		echo "débogage USB, autoriser cet ordinateur sur le téléphone, puis relancer." >&2; exit 1; }
	@mkdir -p $(DEMO_ANDROID_RUNTIME_DIR)
	@if [ -f $(DEMO_ANDROID_PID_FILE) ] && kill -0 "$$(cat $(DEMO_ANDROID_PID_FILE))" 2>/dev/null; then \
		echo "==> API démo déjà lancée (PID $$(cat $(DEMO_ANDROID_PID_FILE))) — réutilisée telle quelle." ; \
	else \
		set -e; \
		if docker exec $(PG_CONTAINER) psql -U cubiqq -d $(DEV_DB_NAME) -tc \
			"SELECT 1 FROM pg_database WHERE datname = '$(DEMO_DB_NAME)'" | grep -q 1; then \
			deja_existante=1; \
		else \
			deja_existante=0; \
			docker exec $(PG_CONTAINER) psql -U cubiqq -d $(DEV_DB_NAME) -c "CREATE DATABASE $(DEMO_DB_NAME)"; \
		fi; \
		CUBIQQ_DATABASE_URL=$(DEMO_DB_URL) uv run python -m alembic upgrade head; \
		if [ "$$deja_existante" = "0" ]; then \
			echo "==> Nouvelle base de démo — peuplement initial (scripts/seed_demo.py)."; \
			CUBIQQ_DATABASE_URL=$(DEMO_DB_URL) \
				CUBIQQ_DEMO_EMAIL=$(DEMO_EMAIL) \
				CUBIQQ_DEMO_MOT_DE_PASSE=$(DEMO_PASSWORD) \
				uv run python scripts/seed_demo.py; \
		else \
			echo "==> Base de démo déjà existante — conservée telle quelle (pas de re-seed, pour ne pas" ; \
			echo "    écraser ce qui a été ajouté en direct). Faire 'make demo-down' avant pour repartir de zéro."; \
		fi; \
		CUBIQQ_DATABASE_URL=$(DEMO_DB_URL) uv run python scripts/assurer_compte_demo_android.py; \
		echo "==> Démarrage de l'API démo en arrière-plan (port $(DEMO_API_PORT), logs : $(DEMO_ANDROID_LOG_FILE))."; \
		CUBIQQ_DATABASE_URL=$(DEMO_DB_URL) \
			nohup uv run uvicorn api.main:app --port $(DEMO_API_PORT) \
			> $(DEMO_ANDROID_LOG_FILE) 2>&1 & \
		echo $$! > $(DEMO_ANDROID_PID_FILE); \
		sleep 2; \
	fi
	adb reverse tcp:$(DEMO_API_PORT) tcp:$(DEMO_API_PORT)
	@echo "==> Compilation de l'APK release."
	cd $(APP_DIR) && flutter build apk --release \
		--dart-define=API_BASE_URL=http://localhost:$(DEMO_API_PORT) \
		--dart-define=DEMO_EMAIL=$(DEMO_ANDROID_EMAIL) \
		--dart-define=DEMO_MOT_DE_PASSE=$(DEMO_ANDROID_PASSWORD)
	@echo "==> Installation sur le téléphone (adb install)."
	adb install -r $(ANDROID_APK_PATH)
	adb shell monkey -p $(ANDROID_APP_ID) -c android.intent.category.LAUNCHER 1 >/dev/null
	@echo "==> App installée et lancée sur le téléphone."
	@echo "    Compte démo (rôle employé, périmètre worker) : $(DEMO_ANDROID_EMAIL) / $(DEMO_ANDROID_PASSWORD) (bouton de connexion en un clic)."
	@echo "    Le téléphone doit rester branché en USB pendant la démo (adb reverse, pas de wifi requis)."
	@echo "    Arrêt propre : make demo-android-down"

demo-android-down: ## Arrête l'API démo lancée par demo-android-tethered et retire le pont adb reverse (la base et l'app installée sont conservées)
	@if [ -f $(DEMO_ANDROID_PID_FILE) ]; then \
		kill "$$(cat $(DEMO_ANDROID_PID_FILE))" 2>/dev/null || true; \
		rm -f $(DEMO_ANDROID_PID_FILE); \
		echo "==> API démo arrêtée."; \
	else \
		echo "==> Aucune API démo en cours (rien à arrêter)."; \
	fi
	-adb reverse --remove tcp:$(DEMO_API_PORT) 2>/dev/null
	@echo "==> Base '$(DEMO_DB_NAME)' et app installée sur le téléphone conservées."
	@echo "    Pour tout supprimer : make demo-down, puis désinstaller l'app depuis le téléphone."

# --- Nettoyage ---------------------------------------------------------------------------

clean: ## Arrête les conteneurs et nettoie les artefacts de build Flutter (et web/dist si présent)
	docker compose down
	cd $(APP_DIR) && flutter clean
	@if [ -d $(DATA_WEB_DIR) ]; then \
		echo "==> Nettoyage de $(DATA_WEB_DIR)/dist (node_modules conservé, voir web-install)."; \
		rm -rf $(DATA_WEB_DIR)/dist; \
	fi
