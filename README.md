<p align="center">
  <img src="assets/logo.svg" width="88" alt="The overflowstack logo: three dark bars fanned out on an orange tile">
</p>

<h1 align="center">overflowstack</h1>

A [Copier](https://copier.readthedocs.io) template for a new web project: React and TypeScript on the front, FastAPI or Rust with Postgres on the back, and a set of checks that a coding agent has to pass before its work counts as done.

The idea is simple. An agent saying "done" and a green test run are both weak evidence. So every rule in this template is a check that runs by itself, fails with a message that says what to do, and cannot be switched off without a person seeing it.

## Start a project

```bash
uvx copier copy gh:krishnarathore12/overflowstack my-app   # or a local path to this folder
cd my-app
make setup      # git, dependencies, git hooks, database, API types, first commit
make doctor     # confirms the setup is complete
make verify     # every check
```

Then ask the agent for a design system and approve it, before the first feature. `make feature` refuses until you do. See [The design system](#the-design-system).

Copier asks which backend you want: Python (the default) or Rust. For Rust it also asks whether to prove the business rules in Lean. See [The Rust backend](#the-rust-backend).

You need `git`, `make`, [`uv`](https://docs.astral.sh/uv/), Node 26 with `pnpm`, `jq`, `gitleaks`, and Postgres (Docker Compose, or any server at `DATABASE_URL`).

Later, `uvx copier update` pulls new checks into the project. It needs this repository to have tagged releases.

## What a generated project contains

| Part | Tools |
|---|---|
| Frontend | React 19, Vite 8, TypeScript 7, Tailwind 4, shadcn/ui, TanStack Router, TanStack Query, React Hook Form, Zod, pnpm |
| Backend | Python 3.13, FastAPI, Pydantic 2, SQLAlchemy 2 (typed), psycopg 3, Alembic, structlog, uv |
| Database | Postgres 17 |
| Frontend checks | oxlint (type-aware, with accessibility rules), `tsc -b`, Prettier, Vitest, Testing Library, Playwright, knip, ast-grep |
| Design checks | fourteen ast-grep rules, a check of the design system itself, [impeccable](https://github.com/pbakaus/impeccable)'s detector on the source and on the rendered page |
| Backend checks | Ruff, mypy strict, import-linter, pytest, pytest-alembic, Schemathesis, deptry |
| Across both | generated API types (openapi-typescript), a route tree check, a layout check, a no-comments check, a diff check |

## The Rust backend

```bash
uvx copier copy --data backend=rust --data proofs=true gh:krishnarathore12/overflowstack my-app
```

The frontend, the browser tests and the `make` commands are the same as with Python. The API behaves the same, and the checks are as strict.

| Part | Tools |
|---|---|
| Backend | Rust 1.100, Axum, SQLx, utoipa, garde, tracing |
| Backend checks | rustfmt, Clippy, cargo-nextest, `cargo sqlx prepare --check`, Schemathesis, cargo-shear, cargo-deny, ast-grep |
| The checks themselves | a Rust program in `scripts/`, so the project has no Python code |
| Proofs (optional) | Hax and Lean 4 |

You also need [Rust](https://rustup.rs). `make setup` installs the other tools. `uv` is still needed to run Schemathesis and Copier.

With `proofs=true`, Hax translates `backend/crates/rules/` to Lean, and three claims about paging are proved for every possible input. A person owns the claims; an agent may write the proofs. The claims are proved for Hax's translation of the Rust code. The translation itself is trusted, and the rest of the app is tested, not proved. The Lean libraries take about 8 GB, once for all projects on a machine.

`make verify-fast` runs 15 checks and `make verify` runs 23, or 25 with proofs. On your machine, `make verify` does not prove unchanged rules again; CI always does.

## When the checks run

| When | What runs |
|---|---|
| After each edit by Claude Code | formatter, linter, no-comments check and design check on the edited file |
| When Claude Code finishes a turn | `make verify-fast` if files changed, committed or not; a failure sends the agent back to fix it, up to four times |
| `git commit` | credential scan and `make verify-fast`. Refused if the files in the folder differ from what is staged |
| `git push` | `make verify`. Refused if the folder differs from the commit being pushed |
| Pull request | `make verify`, changed-line coverage, the diff check from `main`, and a summary for the human who merges |

With Python, `make verify-fast` runs 16 checks and needs no database. `make verify` runs 21, including database tests, migration tests, API fuzzing and browser tests.

## Three ideas that shape it

- **Rules live in checks, not documents.** `AGENTS.md` is two lines and a check fails if it grows. A new rule becomes a lint rule, a type, a test, or a script's failure message.
- **Folders are named by feature.** `backend/app/features/notes/` and `frontend/src/features/notes/` hold everything about notes. `make feature name=invoices` creates both sides from the sample. Names can have several words, such as `line_items`.
- **The agent cannot lower the bar unnoticed.** The diff check compares a change with `main` and fails on new suppressions, skipped, deleted or emptied tests, lint rules turned off, looser limits, edited old migrations and new migrations that delete data. On a pull request it runs a second time from `main`'s own copy, so a change cannot rewrite its own judge, and there any change to a check fails too. A person accepts an exception with the `ratchet-override` label. GitHub cannot tell you from an agent that uses your account, so Claude Code is told not to touch that label.

## The design system

Each project builds its own design system from shadcn components before it builds screens. Screens then use only that, so a change of look happens in one place, and an agent cannot add custom UI to the screen it is editing.

| Layer | Where | What it holds |
|---|---|---|
| Tokens | `frontend/src/index.css` | Colours for light and dark, type, radius and shadow. Tailwind's own colours are switched off |
| Components | `frontend/src/components/ui/` | shadcn components, tuned to the project, and nothing shadcn does not have |
| Patterns | `frontend/src/components/patterns/` | What the product repeats, such as a page header |
| Screens | `frontend/src/features/`, `frontend/src/routes/` | Arrangement only: flex, grid, gap, padding and width. No colour, font, border, radius or shadow |

The design guide, at `/design` in the running app, shows every component and pattern in each state. Nothing links to it. A check fails when a component or pattern is missing from it, and the browser tests scan it at both widths, in light and dark.

- `make component name="select pagination"` adds components from shadcn. A new component often brings stock copies of ones you already tuned, such as `button`. The command puts yours back, lists what is new, and fails until the type check passes.
- `make design-approved` records in `app.json` that you approved the design system. Until then, `make feature` refuses. `make design-approved stock=1` keeps the plain shadcn look on purpose. Claude Code asks you before running it, and the pull request summary lists the change.
- Lint rules stop hand-made controls, UI libraries, inline styles and look classes in screens. Their messages say which layer to change instead.
- A project made before this has no `"design"` value in `app.json`, and is never blocked.

The `design-system` skill covers the judgment: agreeing a direction with you, tuning the components, and showing you pictures before the first screen.

## When something breaks

Every response carries a request ID. The error screens show it, and the backend logs one line per request under it: route, status, time and number of database queries. `make logs errors=1` or `make logs request=<id>` shows what happened, with library frames cut from the traceback. A failed browser test prints the backend's side of that test, so an agent sees the line that crashed and not only the button that did nothing.

Each address is a file in `frontend/src/routes/`. Every route gets the shared loading, error and not-found screens, and its page number and filters live in the address, checked by a Zod schema.

## Side by side

`make setup` writes a `.env` with ports, a database password and a container name that belong to that folder alone. Two projects, or two git worktrees with an agent in each, can run at the same time without touching each other's data. There is no shared default database: without a `.env` or a `DATABASE_URL`, the app stops and says so. If `DATABASE_URL` is set when you run `make setup`, the project uses that server instead.

## Skills

Claude Code and Codex share these skills in every generated project. Each folder under `.agents/skills/` links to its source in `.claude/skills/`.

| Skill | What it does |
|---|---|
| `add-check` | Turns a correction into a check, and proves it by planting the mistake |
| `build-feature` | Takes a request from `make feature` to a working screen, including what the sample lacks |
| `design-system` | Builds the design system with you before the first screen, and puts every later change of look, and every missing component, into it |
| `review-ui` | Opens pictures of the rendered screens and fixes what no detector sees |
| `prove` | Only with `proofs=true`: takes a business rule from one sentence to a proof in Lean, and stops with the numbers if the rule is false |

Both agents can select a skill from the request. In Codex, you can also name one directly with `$add-check`, `$build-feature`, `$design-system`, or `$review-ui`. A check keeps the skills short and confirms that the commands they mention exist. The edit and end-of-turn hooks are specific to Claude Code. `make setup` also links the skill that ships inside FastAPI for Claude Code.

Two more are worth installing for yourself, in `~/.claude/skills`: [shadcn/ui](https://ui.shadcn.com/docs/skills) and [Supabase's Postgres practices](https://github.com/supabase/agent-skills).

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
uv run --no-project --python 3.13 python tests/run.py generate /tmp/probe      # add --backend rust, and --proofs
uv run --no-project --python 3.13 python tests/run.py green /tmp/probe      # a fresh project passes
uv run --no-project --python 3.13 python tests/run.py canaries /tmp/probe   # every planted mistake is caught
uv run --no-project --python 3.13 python tests/run.py hooks /tmp/probe      # hook scripts behave
uv run --no-project --python 3.13 python tests/run.py cache /tmp/probe      # skipping unchanged checks never hides a change
uv run --no-project --python 3.13 python tests/run.py design /tmp/probe     # the design gate and `make component`; needs the network for shadcn
uv run --no-project --python 3.13 python tests/run.py gates /tmp/probe      # the commit, push, stop and pull request gates cannot be walked around
uv run --no-project --python 3.13 python tests/run.py features /tmp/probe   # `make feature` with two-word, irregular and refused names
uv run --no-project --python 3.13 python tests/run.py isolation             # takes --backend rust too; two projects never share a database or a port
uv run --no-project --python 3.13 python tests/run.py update                # takes --backend rust too; an update leaves no conflicts
```

Results on 27 December 2026, after the design system was added, on an Apple-silicon Mac against a local Postgres 17. Rows marked * are from 23 December and rows marked ** from 15 December; they were not run again:

| Test | Result |
|---|---|
| Fresh project, `make verify-fast` | 16 checks pass; 4.4 s with every check run, 1.5 s after a backend edit, 3.2 s after a frontend edit, 0.2 s when nothing changed |
| Fresh project, `make verify` | 21 checks pass in 72 s while a second project ran its planted mistakes, most of it browser tests, which now include the design guide; it never skips a check |
| Skipping unchanged checks | 9 of 9 behaviours; 80 of 80 planted mistakes still fail the quick run right after a skipped, passing run |
| Planted mistakes | 92 of 92 caught, each by the check that owns it, 31 of them aimed at the design system. With Rust, 98 of 98 |
| Commit, push, stop and pull request gates (`gates`) | 15 of 15 behaviours, with Python and with Rust: hidden changes are refused, and a change that switches off its own diff check is still caught |
| Feature names (`features`) | 8 of 8 behaviours, with Python and with Rust: `line_items` and `categories` pass every check once the header links to them, and `returns`, `cases`, `links` and `news` are refused |
| Hook scripts, fed sample input | 22 of 22 behaviours |
| The design system (`design`) | 17 of 17 behaviours: layout and plain words pass, `make component` keeps your files and reports the type check, `make feature` waits for approval, a cream background passes the rendered scan |
| `copier update` from v0.1.0 to v0.2.0 | 8 of 8 behaviours, no conflict markers |
| Two projects side by side | 7 of 7 isolation behaviours |
| Two projects, each with its own Docker Postgres * | both pass all 21 checks at the same time, and a note saved in one does not appear in the other |
| `make setup` then `make doctor` * | works, and is safe to run again |
| `git commit` and `git push` hooks ** | a bad commit is refused; a good push runs every check |
| `make feature name=invoices` * | passes all 21 checks once the header links to it |
| Skills in real Claude Code sessions, one request each, skill never named ** | 3 of 3 picked the right skill and finished with passing checks |
| Hooks in a real Claude Code session ** | the session-start hook ran; the stop hook blocked a type error, and the agent fixed it |
| Credential scan ** | a planted AWS key is refused at commit |

Results for the Rust backend with proofs on 27 December 2026, after the design system was added, on an Apple M5 against a local Postgres 17. The row marked * is from 26 December, before the design system:

| Test | Result |
|---|---|
| Fresh project, `make verify-fast` | 15 checks pass; 2.6 s once built, 5 to 8 s after a backend edit, about 0.4 s when nothing changed |
| Fresh project, `make verify` | 25 checks pass in 27 to 33 s once warm, with the proofs skipped because the rules had not changed. Checking the proofs alone takes 28 to 50 s. The first run took about 2 minutes |
| Planted mistakes | 105 of 105 caught, 11 of them in the proofs |
| Hooks, skipping unchanged checks, the design system, isolation, `copier update` | 22 of 22, 12 of 12, 17 of 17, 7 of 7, 8 of 8 |
| `make feature name=invoices` * | passes all 25 checks once the header links to it |

## Not tested yet

- The `design-system` skill beyond one trial project, which used Claude Code and Python, and in Codex.
- The skills beyond one request each, and the edit hook in a real session. The edit hook was run by hand with sample input.
- Dark mode in the screens. The design guide is scanned in dark at both widths, but nothing in the sample screens turns dark mode on, so no scan covers them in dark.
- The GitHub Actions workflows inside a generated project, including `diff-check`, and `scripts/github_ruleset.sh`. They have never run.
- Changed-line coverage, the migration SQL report and the weekly reports. Written, not run.
- Windows. The ast-grep call in `frontend/package.json` uses a path that will not work on Windows.

## Licence

[MIT](LICENSE).

## Credit

The approach comes from Lauren Tan's (poteto) talk ["All Code Is Slop (Except Mine)"](https://youtu.be/O_zcc6Xl12g) on the AI Engineer channel, and Cursor's [pstack](https://github.com/cursor/plugins/tree/main/pstack) plugin: turn every correction into a deterministic check, and make the agent prove its work by running the real thing.

The design detector and much of the thinking behind `review-ui` come from [impeccable](https://github.com/pbakaus/impeccable) (Apache-2.0). `add-check` follows pstack's `correct` skill (MIT).
