---
name: adopt
description: Brings an existing project into overflowstack without changing what it does. Use when the user wants overflowstack, or its checks, in a project that was not made with it. For one that was, use `uvx copier update` instead.
---

# Adopt an existing project

The old app keeps working, from two folders named `old`. Its problems are counted and frozen, and new code follows every rule. This is not a refactor: change only what is needed to move it.

**Never touch a live database, and never commit, push or deploy unless the user has asked for it.** If they have not agreed to commits on a branch, ask before step 1.

## 1. Check that it fits

- The backend is Python with FastAPI, the frontend is React with Vite, and the database is Postgres. Otherwise stop and say so.
- If `.copier-answers.yml` names overflowstack, stop: run `uvx copier update --defaults`, then `make baseline`.
- `git status` is clean. If not, stop and ask.
- Run the old tests and the old build, and write down the results. If they fail, ask before going on.

## 2. Put the template in

1. `git tag before-overflowstack && git switch -c adopt-overflowstack && mkdir old`
2. **Move `.env` away first:** `mv .env old/.env`. The new commands would otherwise use its `DATABASE_URL`, which may be the live one. Check that the shell does not set `DATABASE_URL` either.
3. `git mv` every tracked file and folder into `old/`, **except `.gitignore`**, and commit. It must stay until the template is in, or the next commit would take in private files.
4. `git mv .gitignore old/`, then `uvx copier copy --defaults -d project_name="<Name>" gh:krishnarathore12/overflowstack .`
5. Add the lines of `old/.gitignore` to the new `.gitignore`. Read `git status --short` **before staging**: if private files, data or keys show up, ignore them first. Then commit.
6. Do not run `make setup`: on GitHub it also sets a merge rule. Run its parts: `uv run --no-project --python 3.13 python scripts/environment.py`, which writes a new `.env`, then `uv sync` in `backend`, and `pnpm install` and `pnpm exec playwright install --only-shell chromium` in `frontend`.
7. Start the old app from `old/`, on an empty local database. With Playwright, take a picture of each page, at 1280 and 390 pixels wide, into `.verify/before/`.

## 3. Take the sample out

Delete Notes on both sides: `backend/app/features/notes`, its migration, `frontend/src/features/notes`, `frontend/src/routes/notes.tsx` and `frontend/e2e/notes.spec.ts`.

These tests use Notes as their example: `test_contract.py`, `test_health.py` and `test_request_log.py` in `backend/tests`, `screens.test.tsx`, and `e2e/app.spec.ts`. Point the backend ones at `/api/health` now, and the others at an old page after step 5. Keep what each one proves.

`make feature` copies the sample, so until the project has a feature of its own to copy, new ones are made by hand.

## 4. Move the backend

1. `git mv` the Python code to `backend/app/old/`, with its tests in `backend/app/old/tests/`. Rewrite its imports to `app.old.…`, and remove any change to `sys.path`. Correct every path built from `__file__`, also the one that finds `.env`.
2. Add its packages, and `starlette`, with `uv add`. Put the settings it needs in the new `.env`, without any live address.
3. Add the old app at the end of `create_app`, with `application.router.routes.append(OldRoutes("", app=old_app))`. Its addresses, sign-in and middleware stay as they were. Not `application.mount`: that hides the new app's own answers.

   ```python
   class OldRoutes(Mount):
       @override
       def matches(self, scope: Scope) -> tuple[Match, Scope]:
           _, child = super().matches(scope)
           found = {route.matches({**scope, **child})[0] for route in self.routes}
           return next(((match, child) for match in (Match.FULL, Match.PARTIAL) if match in found), (Match.NONE, {}))
   ```

   If the old app has startup or shutdown code, give the new app a lifespan with `async with old_app.router.lifespan_context(old_app): yield`. Nothing else calls it.
4. In a `conftest.py` beside the old tests, mark those that need a database with `db`, and let their warnings pass.
5. Run `make api-types`.

## 5. Move the frontend

1. `git mv` the pages, components and helpers to `frontend/src/old/`, and rewrite `@/…` to `@/old/…`. Add its packages with `pnpm add`.
2. Keep its own router. For each first part of an address, add a small route file that shows the old app, such as `routes/orders.$.tsx` for `/orders/…`. One route for everything would hide "page not found". Send `/` where it went before.
3. The old app has its own header. In `__root.tsx`, return only `<Outlet />` when `useLocation().pathname` is one of those addresses, and the new header and `<main>` everywhere else, with one link in the header back to the old app.
4. Import the old styles in `index.css`, after the other imports, without their own `@import "tailwindcss"`. If they use Tailwind's own colours, such as `bg-blue-500`, move the `@theme` block that switches those off to `src/palette-off.css`, and make that the very first import.
5. Set the font in `index.css` to the one the old app had, and take out styles for plain elements, such as `h1`, that change its pages.

## 6. The database

1. List both sets of tables in `migrations/env.py`: `target_metadata = [Base.metadata, old_metadata]`. If the project has Alembic migrations, move those in and skip to 3.
2. On the **new, empty** local database, run `make migration m="tables from before"`. Read it: it must only create tables.
3. Ask the user for the structure of the live database, without its data (`pg_dump --schema-only`). Load it into a second local database, and run `uv run alembic stamp head` and `uv run alembic check` on that, with `DATABASE_URL` set for the one command. Any difference must be fixed in the migration.
4. For the live database, give the user one command, `alembic stamp head`, to run after a backup. It writes a version number and changes no table.

## 7. Finish

1. Move the old README and agent rules (`CLAUDE.md`, `AGENTS.md`) to `docs/before-overflowstack.md`, and merge the permissions of `old/.claude/settings.json`. Agents no longer read those rules, so list for the user the ones no check covers. Give documents and research a folder of their own. In the end `old/` at the top holds only ignored files: ask the user about those, and delete none yourself.
2. `make format`, in a commit of its own, listed in `.git-blame-ignore-revs`. It also removes unused imports, so run the old tests after it.
3. `make baseline`. Read `baseline.json`: it should name old files, and what only Notes used. If it names code you wrote, fix that and run it again.
4. `make verify`. What still fails is not debt: fix it without changing what the app does. Then switch the git hooks on with `git config core.hooksPath .githooks`, and commit.
5. Run the old tests, take the same pictures again, and compare each pair. Fix differences you caused, or tell the user why they stay.
6. Show the user `make debt` and the pages. On GitHub, the pull request needs the `ratchet-override` label, which only the user adds. Offer `bash scripts/github_ruleset.sh`, which makes `verify` required for merging, and run it only if they say yes.

## Reply with

The old tests before and after, each page that looks different, how many old problems were counted, the command for the live database, and what was not verified. Then offer to clean up one feature with the `refactor` skill.
