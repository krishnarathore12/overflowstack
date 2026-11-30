<p align="center">
  <img src="assets/logo.svg" width="88" alt="The overflowstack logo: three dark bars fanned out on an orange tile">
</p>

<h1 align="center">overflowstack</h1>

A [Copier](https://copier.readthedocs.io) template for a new web project: React and TypeScript on the front, FastAPI and Postgres on the back, and a set of checks that a coding agent has to pass before its work counts as done.

The idea is simple. An agent saying "done" and a green test run are both weak evidence. So every rule in this template is a check that runs by itself, fails with a message that says what to do, and cannot be quietly switched off.

## Start a project

```bash
uvx copier copy gh:krishnarathore12/overflowstack my-app   # or a local path to this folder
cd my-app
make setup      # git, dependencies, git hooks, database, API types, first commit
make doctor     # confirms the setup is complete
make verify     # every check
```

You need `git`, `make`, [`uv`](https://docs.astral.sh/uv/), Node 26 with `pnpm`, `jq`, `gitleaks`, and Postgres (Docker Compose, or any server at `DATABASE_URL`).

Later, `uvx copier update` pulls new checks into the project. It needs this repository to have tagged releases.

## What a generated project contains

| Part | Tools |
|---|---|
| Frontend | React 19, Vite 8, TypeScript 7, Tailwind 4, shadcn/ui, TanStack Query, React Hook Form, Zod, pnpm |
| Backend | Python 3.13, FastAPI, Pydantic 2, SQLAlchemy 2 (typed), psycopg 3, Alembic, uv |
| Database | Postgres 17 |
| Frontend checks | oxlint (type-aware), `tsc -b`, Prettier, Vitest, Testing Library, Playwright, knip, ast-grep |
| Backend checks | Ruff, mypy strict, import-linter, pytest, pytest-alembic, Schemathesis, deptry |
| Across both | generated API types (openapi-typescript), a layout check, a no-comments check, a diff check |

## When the checks run

| When | What runs |
|---|---|
| After each edit by Claude Code | formatter, linter and no-comments check on the edited file |
| When Claude Code finishes a turn | `make verify-fast` if files changed; a failure sends the agent back to fix it, up to four times |
| `git commit` | credential scan and `make verify-fast` |
| `git push` | `make verify` |
| Pull request | `make verify`, changed-line coverage, and a summary for the human who merges |

`make verify-fast` runs 14 checks and needs no database. `make verify` runs 19, including database tests, migration tests, API fuzzing and browser tests.

## Three ideas that shape it

- **Rules live in checks, not documents.** `AGENTS.md` is two lines and a check fails if it grows. A new rule becomes a lint rule, a type, a test, or a script's failure message.
- **Folders are named by feature.** `backend/app/features/notes/` and `frontend/src/features/notes/` hold everything about notes. `make feature name=invoices` creates both sides from the sample.
- **The agent cannot lower the bar unnoticed.** The diff check compares a change with `main` and fails on new suppressions, skipped or deleted tests, looser limits and edited old migrations. Only a human can accept an exception, with a pull request label.

## Repository layout

```
copier.yml       questions, and which files a project owns after the first copy
template/        the project that gets generated
tests/run.py     self-tests for the template
site/            the companion website (Vite, React, TypeScript, shadcn/ui); `pnpm --dir site install && pnpm --dir site dev`
```

Do not install dependencies inside `template/`. Copier copies that folder as it is on disk, so a stray `node_modules` or `.venv` breaks generation. Work in a generated copy instead.

## Self-tests

```bash
uv run --no-project --python 3.13 python tests/run.py generate /tmp/probe
uv run --no-project --python 3.13 python tests/run.py green /tmp/probe      # a fresh project passes
uv run --no-project --python 3.13 python tests/run.py canaries /tmp/probe   # every planted mistake is caught
uv run --no-project --python 3.13 python tests/run.py hooks /tmp/probe      # hook scripts behave
uv run --no-project --python 3.13 python tests/run.py cache /tmp/probe      # skipping unchanged checks never hides a change
uv run --no-project --python 3.13 python tests/run.py update                # an update leaves no conflicts
```

Results on 29 November 2026, on an Apple-silicon Mac against a local Postgres 17:

| Test | Result |
|---|---|
| Fresh project, `make verify-fast` | 14 checks pass; about 16 s on the very first run (done inside `make setup`), 2.2 s with every check forced, 1.3 s after a backend edit, 1.8 s after a frontend edit, 0.1 s when nothing changed |
| Fresh project, `make verify` | 19 checks pass in 9.3 s once warm; it never skips a check |
| Skipping unchanged checks | 9 of 9 behaviours; 23 of 23 planted mistakes still fail the quick run right after a skipped, passing run |
| Planted mistakes | 29 of 29 caught, each by the check that owns it |
| Hook scripts, fed sample input | 13 of 13 behaviours |
| `copier update` from v0.1.0 to v0.2.0 | 8 of 8 behaviours, no conflict markers |
| `make setup` then `make doctor` | works; doctor correctly reports the missing `gitleaks` |
| `git commit` and `git push` hooks | a bad commit is refused; a good push runs all 19 checks |
| `make feature name=invoices` | output passes 17 checks; its browser test waits until the page shows it |

## Not tested yet

- The hooks inside a real Claude Code session. The scripts were run by hand with sample input.
- The GitHub Actions workflows and `scripts/github_ruleset.sh`. They have never run.
- Postgres through Docker Compose. Docker was unavailable, so a local server stood in.
- The credential scan. `gitleaks` was not installed; only the "scanner missing, commit refused" path was seen.
- Changed-line coverage, the migration SQL report and the weekly reports. Written, not run.
- Linux and Windows. The ast-grep call in `frontend/package.json` uses a path that will not work on Windows.

## Credit

The approach comes from Lauren Tan's (poteto) talk ["All Code Is Slop (Except Mine)"](https://youtu.be/O_zcc6Xl12g) on the AI Engineer channel, and Cursor's [pstack](https://github.com/cursor/plugins/tree/main/pstack) plugin: turn every correction into a deterministic check, and make the agent prove its work by running the real thing.
