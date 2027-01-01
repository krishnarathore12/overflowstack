SHELL := /bin/bash
.DEFAULT_GOAL := help

from-env-file = $(shell sed -n 's/^$(1)=//p' .env 2>/dev/null)
API_PORT ?= $(or $(call from-env-file,API_PORT),8000)
WEB_PORT ?= $(or $(call from-env-file,WEB_PORT),5173)
PY := uv run --no-project --python 3.13 python
BACKEND := cd backend && uv run --locked
FRONTEND := cd frontend && pnpm --silent

export API_PORT WEB_PORT

.PHONY: help setup doctor verify-fast verify check accept baseline debt pictures fingerprint api-types routes logs db-up db-down migrate migration dev dev-api dev-web feature remove-notes component looks design-approved canvas screen screen-approved format relock template-news secrets

help: ## List the commands
	@awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z_-]+:.*## / {printf "  make %-16s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

setup: ## First-time setup: git, dependencies, git hooks, database, API types
	@bash scripts/setup.sh

doctor: ## Check that tools, hooks, the database and the GitHub merge rule are in place
	@$(PY) scripts/doctor.py

verify-fast: ## Quick checks: lint, types, unit tests, diff check. No database needed
	@$(PY) scripts/verify.py fast

verify: ## Every check, including database, API fuzzing and browser tests
	@$(PY) scripts/verify.py full

check: ## Run one check by name: make check name=backend-lint
	@$(PY) scripts/verify.py $(if $(name),full --only "$(name)",list)

accept: export ACCEPT_RULE := $(value rule)
accept: export ACCEPT_WHERE := $(value where)
accept: export ACCEPT_PAGE := $(value page)
accept: export ACCEPT_REASON := $(value reason)
accept: ## The user wants one exception to a check, in one place: make accept rule=nested-cards where="#answers" reason="..."
	@$(PY) scripts/accept.py

baseline: ## Allow the problems this project already has, and lower the count after you fix some. update=1 after a template update
	@$(PY) scripts/baseline.py write $(if $(update),--update)

debt: ## The old problems that are left, by area: make debt name=leads
	@$(PY) scripts/baseline.py debt $(if $(name),--name "$(name)")

pictures: ## Pictures of a feature from its browser test, to compare a refactor: make pictures name=leads save=before, later save=after
	@$(PY) scripts/pictures.py "$(name)" "$(save)"

fingerprint:
	@$(PY) scripts/verify.py fingerprint

api-types: ## Regenerate backend/openapi.json and the frontend API types
	@$(BACKEND) python -m app.openapi
	@$(FRONTEND) api-types

routes: ## Regenerate the frontend route tree from frontend/src/routes
	@$(FRONTEND) routes

logs: ## What the backend logged, by request: make logs errors=1, route=/api/notes, request=<id>, source=e2e, last=50
	@$(PY) scripts/logs.py $(if $(source),--source "$(source)") $(if $(request),--request "$(request)") $(if $(route),--route "$(route)") $(if $(errors),--errors) $(if $(last),--last "$(last)")

db-up: ## Start Postgres (reuses a server already answering at DATABASE_URL)
	@$(BACKEND) python ../scripts/db.py ensure

db-down: ## Stop the Docker Compose Postgres
	@docker compose down

migrate: db-up ## Apply database migrations
	@$(BACKEND) alembic upgrade head

migration: db-up ## Create a migration from model changes: make migration m="add invoices"
	@$(BACKEND) alembic upgrade head
	@$(BACKEND) alembic revision --autogenerate -m "$(m)"

dev-api:
	@$(BACKEND) env LOG_FILE="$(CURDIR)/.logs/dev.jsonl" uvicorn app.main:app --reload --reload-dir app --port $(API_PORT)

dev-web:
	@$(FRONTEND) dev

dev: migrate ## Run the API and the frontend dev server together
	@$(MAKE) -j2 dev-api dev-web

feature: ## Create a feature on both sides from the sample: make feature name=invoices
	@$(PY) scripts/new_feature.py "$(name)" $(if $(singular),--singular "$(singular)")

remove-notes: ## Delete the sample feature, once the app has a real one: make remove-notes, or start=invoices to choose the page that opens
	@$(PY) scripts/remove_notes.py --start "$(start)"

component: ## Add shadcn components to the design system, keeping your changed files: make component name="select pagination"
	@$(FRONTEND) component $(name)

looks: ## Try colours, fonts, corners, motion and row height in the running app, then keep one mix: make looks fonts="geist mona-sans" chars="₹", then pick=shown for the look on the screen, or pick="Cobalt, Mona Sans, Square, Calm, Normal"
	@$(FRONTEND) looks --fonts "$(fonts)" --chars "$(chars)" --pick "$(pick)"

design-approved: ## The user approves the design system, so screens can be built. stock=1 keeps the starting look
	@$(PY) scripts/design.py $(if $(stock),--stock)

canvas: ## A design to draw layouts of a page in, with the design system's styles and parts: make canvas name=visits
	@$(FRONTEND) canvas "$(name)"

screen: ## Pictures of a page from its browser test, beside the ones the user approved: make screen name=refunds
	@$(PY) scripts/pictures.py "$(name)" draft

screen-approved: ## The user approves that page, on made-up data or finished: keep its pictures in design/: make screen-approved name=refunds
	@$(PY) scripts/pictures.py "$(name)" approved

format: ## Format every file
	@$(BACKEND) ruff format .
	@$(BACKEND) ruff check --fix --quiet . || true
	@$(FRONTEND) format

relock: ## Rebuild both lockfiles after a dependency change
	@cd backend && uv lock
	@cd frontend && pnpm install --lockfile-only

template-news: ## After `copier update`: what is new in the template for files that are yours. from=<version> compares with an older one
	@$(PY) scripts/template_news.py $(if $(from),--from "$(from)")

secrets: ## Scan for committed credentials
	@bash scripts/secrets.sh
