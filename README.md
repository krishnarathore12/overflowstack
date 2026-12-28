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

`make verify-fast` runs 15 checks and `make verify` runs 24, or 26 with proofs. On your machine, `make verify` does not prove unchanged rules again; CI always does.

## When the checks run

| When | What runs |
|---|---|
| After each edit by Claude Code | formatter, linter, no-comments check and design check on the edited file |
| When Claude Code finishes a turn | `make verify-fast` if files changed, committed or not; a failure sends the agent back to fix it, up to four times |
| `git commit` | credential scan and `make verify-fast`. Refused if the files in the folder differ from what is staged, except for a page's `brief.md` that still waits for approval |
| `git push` | `make verify`. Refused if the folder differs from the commit being pushed |
| Pull request | `make verify`, changed-line coverage, the diff check from `main`, and a summary for the human who merges |

Claude Code runs the first two only when its session is in the project's folder. A session that started somewhere else, such as the one that created the project, needs `/cd <folder>` first, and only you can type that. It needs Claude Code 2.1.345 or later. With Python, `make doctor` warns when the hooks have not run in the current session.

With Python, `make verify-fast` runs 16 checks and needs no database. `make verify` runs 22, including database tests, migration tests, API fuzzing and browser tests.

## Three ideas that shape it

- **Rules live in checks, not documents.** `AGENTS.md` is two lines and a check fails if it grows. A new rule becomes a lint rule, a type, a test, or a script's failure message.
- **Folders are named by feature.** `backend/app/features/notes/` and `frontend/src/features/notes/` hold everything about notes. `make feature name=invoices` creates both sides from the sample. Names can have several words, such as `line_items`. With Python, `make feature` and the diff check print a note when the sample has changed, because every new feature is copied from it.
- **The agent cannot lower the bar unnoticed.** The diff check compares a change with `main` and fails on new suppressions, skipped, deleted or emptied tests, lint rules turned off, looser limits, edited old migrations and new migrations that delete data. On a pull request it runs a second time from `main`'s own copy, so a change cannot rewrite its own judge, and there any change to a check fails too. A person accepts an exception with the `ratchet-override` label. GitHub cannot tell you from an agent that uses your account, so Claude Code is told not to touch that label.

## The design system

Each project builds its own design system from shadcn components before it builds screens. Screens then use only that, so a change of look happens in one place, and an agent cannot add custom UI to the screen it is editing.

| Layer | Where | What it holds |
|---|---|---|
| Tokens | `frontend/src/index.css` | Colours for light and dark, type, radius and shadow. Tailwind's own colours are switched off |
| Components | `frontend/src/components/ui/` | shadcn components, tuned to the project, and nothing shadcn does not have |
| Patterns | `frontend/src/components/patterns/` | What the product repeats, such as a page header |
| Screens | `frontend/src/features/`, `frontend/src/routes/` | Arrangement only: flex, grid, gap, padding and width. No colour, font, border, radius or shadow |

The design guide, at `/design` in the running app, shows every component and pattern in each state. Nothing links to it. A check fails when a component or pattern is missing from it. The browser tests scan it at both widths, in light and dark, and also open each dialog, menu and select in it.

Building it starts with a choice you make by looking, not by reading names of colours:

```bash
make looks fonts="geist mona-sans host-grotesk" chars="₹"   # the agent has written three palettes; you try every mix
make looks pick=shown                                       # keep the look on your screen
make looks pick="Cobalt, Mona Sans, Square"                 # or name a mix
```

The first command puts a small bar at the bottom of the running app. It switches colours, font, corners, and light or dark on every page. It refuses a palette with text that is hard to read or a colour left out, and a font that lacks a character you need or whose numbers do not line up in a table. The bar saves what your page shows, so "I like the blue one" is enough: `pick=shown` keeps those colours, font and corners. With two tabs open, the one you used last counts. If the choices have changed since, it refuses. The second command writes your choice to `index.css`, installs that one font, and removes the bar. `make looks pick=none` keeps the look you had. The bar never reaches the finished build.

- `make component name="select pagination"` adds components from shadcn. A new component often brings stock copies of ones you already tuned, such as `button`. The command puts yours back, lists what is new, and fails until the type check passes.
- `make design-approved` records in `app.json` that you approved the design system. Until then, `make feature` refuses. `make design-approved stock=1` keeps the plain shadcn look on purpose. Claude Code asks you before running it, and the pull request summary lists the change.
- A new project has `success` and `warning` colours beside `destructive`, readable as text and on their own tint, in light and dark. A palette needs 20 colours for each; the 13 for sidebars and charts are filled in from them. Pages are 1024 px wide, enough for a table, and paragraphs, list rows, form fields and cards stop at a readable width.
- If you have a logo, the `design-system` skill puts it in the header, the guide and the browser tab. It never draws one unless you ask.
- Lint rules stop hand-made controls, UI libraries, inline styles and look classes in screens. Their messages say which layer to change instead.
- A project made before this has no `"design"` value in `app.json`, and is never blocked.

The `design-system` skill covers the judgment: agreeing a direction with you, tuning the components, and showing you pictures before the first screen.

## The screen comes first

A new page starts with what it is for, then the real screen with made-up data. The database and API come after you have approved it, so a change of mind costs no backend work.

| Step | The agent | You |
|---|---|---|
| 1. Purpose | Writes who opens the page, what they decide and what to leave out, in `design/refunds/brief.md` | Approve |
| 2. Screen | Builds the real screen from your design system, fed by one file, `sample.ts` | Open `/refunds`, `/refunds#empty` and `/refunds#error`, then approve |
| 3. Keep it | `make screen-approved name=refunds` saves six pictures beside the brief: with data, empty and failed, on a desktop and a phone | Claude Code asks you first |
| 4. The rest | Builds the database and API, and deletes `sample.ts` | |
| 5. Compare | Puts the finished screen beside those pictures and lists what differs | See any difference |

`make verify` fails while a `sample.ts` is left, so made-up data cannot ship. The quick checks allow it, so the agent can stop and wait for you. The brief and the pictures are ordinary files in git, and the pull request summary lists new pictures. Small changes skip all of this, and you can say "skip the brief".

If the agent runs inside Sutra, a terminal app with a design canvas, it draws two or three layouts there first. Anywhere else it skips that step.

## When something breaks

Every response carries a request ID. The error screens show it, and the backend logs one line per request under it: route, status, time and number of database queries. `make logs errors=1` or `make logs request=<id>` shows what happened, with library frames cut from the traceback. A failed browser test prints the backend's side of that test, so an agent sees the line that crashed and not only the button that did nothing. The output ends with one line for each failed test.

Sometimes Chrome itself freezes, and that looks like a broken app. With Python, `make verify` tells the two apart. If every failed test froze, while taking a picture or while closing the browser, only those tests run once more, in a new browser. A pass then says "The browser froze in 2 tests, and they passed the second time". A second freeze fails with "The browser froze. This is not a design problem". If anything else failed too, nothing is run again. With Rust, a freeze still fails as an ordinary browser test.

Each address is a file in `frontend/src/routes/`. Every route gets the shared loading, error and not-found screens, and its page number and filters live in the address, checked by a Zod schema.

## Side by side

`make setup` writes a `.env` with ports, a database password and a container name that belong to that folder alone. Two projects, or two git worktrees with an agent in each, can run at the same time without touching each other's data. There is no shared default database: without a `.env` or a `DATABASE_URL`, the app stops and says so. If `DATABASE_URL` is set when you run `make setup`, the project uses that server instead.

## Skills

Claude Code and Codex share these skills in every generated project. Each folder under `.agents/skills/` links to its source in `.claude/skills/`.

| Skill | What it does |
|---|---|
| `add-check` | Turns a correction into a check, and proves it by planting the mistake |
| `build-feature` | Takes a request to a screen you approve, with made-up data, and then to the database and API behind it |
| `design-system` | Lets you choose colours, font and corners in the running app, builds the design system before the first screen, and puts every later change of look, and every missing component, into it |
| `design-taste` | Applies the rules in `design/taste.md` to every look and screen, and adds to them when you say "learn from this". Fifteen rules come with it; they are yours to change |
| `product-ux` | Finds out who opens a page and what they decide there, writes it on one page, and waits for your approval |
| `review-ui` | Opens pictures of the rendered screens, compares them with the ones you approved, and fixes what no detector sees |
| `prove` | Only with `proofs=true`: takes a business rule from one sentence to a proof in Lean, and stops with the numbers if the rule is false |

Both agents can select a skill from the request. In Codex, you can also name one directly with `$add-check`, `$build-feature`, `$design-system`, `$design-taste`, `$product-ux`, or `$review-ui`. A check keeps the skills short and confirms that the commands they mention exist. The edit and end-of-turn hooks are specific to Claude Code. `make setup` also links the skill that ships inside FastAPI for Claude Code.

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
uv run --no-project --python 3.13 python tests/run.py looks /tmp/probe      # `make looks`: what it refuses, and what a pick writes; needs the network for fonts
uv run --no-project --python 3.13 python tests/run.py screens /tmp/probe    # a screen with made-up data, its approval, and the switch to real data
uv run --no-project --python 3.13 python tests/run.py freezes /tmp/probe    # a frozen browser is told apart from a broken app; Python only for now
uv run --no-project --python 3.13 python tests/run.py gates /tmp/probe      # the commit, push, stop and pull request gates cannot be walked around
uv run --no-project --python 3.13 python tests/run.py features /tmp/probe   # `make feature` with two-word, irregular and refused names
uv run --no-project --python 3.13 python tests/run.py isolation             # takes --backend rust too; two projects never share a database or a port
uv run --no-project --python 3.13 python tests/run.py update                # takes --backend rust too; an update leaves no conflicts
```

Results on 27 December 2026, after `make looks` and screen-first features were added, on an Apple-silicon Mac against a local Postgres 17. The Python and Rust tests ran at the same time, so times are slower than on a quiet machine. Rows marked * are from 23 December and rows marked ** from 15 December, when there were fewer checks; they were not run again. On 28 December, after the commit gate learned to ignore a draft brief, the self-tests ran again with Python and gave the same counts, except for `gates`, which has three new behaviours. They passed with Python once more after `make doctor` learned to notice missing hooks, which added ten behaviours to `hooks`, and again after `make verify` learned to recognise a frozen browser, which added `freezes`. With Rust, before those last two changes, only `gates`, `hooks`, `design`, `isolation` and `update` were confirmed again that day. On 29 December, after the note about a changed sample was added, all of them but the proofs passed again with Python; that added four behaviours to `gates` and three to `features`. They ran once more with Python that day, after the design system got status colours, a wider page and `pick=shown`. This Mac was stalling at the time: opening a single file could hang for minutes. `freezes` and one scan in `looks` failed because the app's server did not start in time or could not be reached, and passed when run again. Rust was not run that day:

| Test | Result |
|---|---|
| Fresh project, `make verify-fast` | 16 checks pass; 14.5 s with every check run, 2 s after a backend edit, 4.8 s after a frontend edit, 0.3 s when nothing changed |
| Fresh project, `make verify` | 22 checks pass in 55 s, most of it browser tests, which include the design guide; it never skips a check |
| Skipping unchanged checks | 9 of 9 behaviours: every planted mistake in the quick checks still fails right after a skipped, passing run |
| Planted mistakes | 94 of 94 caught, each by the check that owns it. With Rust, 100 of 100 |
| Commit, push, stop and pull request gates (`gates`) | 18 of 18 behaviours, with Python and with Rust: hidden changes are refused, a draft brief does not block a commit, and a change that switches off its own diff check is still caught. With Python on 29 December, 22 of 22: a changed sample file is named in a note |
| Feature names (`features`) | 8 of 8 behaviours, with Python and with Rust: `line_items` and `categories` pass every check once the header links to them, and `returns`, `cases`, `links` and `news` are refused. With Python on 29 December, 11 of 11: `make feature` names the sample files that changed |
| Hook scripts, fed sample input | 32 of 32 behaviours with Python on 28 December, after the hooks began to record their session and `make doctor` began to look for it |
| The design system (`design`) | 17 of 17 behaviours: layout and plain words pass, `make component` keeps your files and reports the type check, `make feature` waits for approval, a cream background passes the rendered scan. With Python on 29 December, 18 of 18: a table with six columns fits a new project, and form fields and cards are as wide as a line of text |
| Choosing a look (`looks`) | 18 of 18 behaviours, with Python and with Rust: hard-to-read palettes, missing colours and unsuitable fonts are refused, being offline changes nothing, a pick is written without harming a customised `index.css`, and nothing of the bar reaches the build. One guide scan failed in the first run, while three projects were being tested at once, and passed when run again. With Python on 29 December, 35 of 35: a palette of 20 colours is enough, hard-to-read status colours are refused, and `pick=shown`, driven through the real bar in a browser, writes the look on the screen |
| Screen first (`screens`) | 9 of 9 behaviours, with Python and with Rust: a screen on made-up data passes the quick checks and fails `make verify`, six pictures are kept, and every check passes after the switch to the real API |
| A frozen browser (`freezes`) | 11 of 11 behaviours with Python on 28 December: a page that locks up once passes the second time and `make verify` says so; one that locks up every time, a design problem, and a freeze beside a real failure all fail. The freezes were planted |
| `copier update` from v0.1.0 to v0.2.0 | 8 of 8 behaviours, no conflict markers |
| Two projects side by side | 7 of 7 isolation behaviours |
| Two projects, each with its own Docker Postgres * | both pass all 21 checks at the same time, and a note saved in one does not appear in the other |
| `make setup` then `make doctor` * | works, and is safe to run again |
| `git commit` and `git push` hooks ** | a bad commit is refused; a good push runs every check |
| `make feature name=invoices` * | passes all 21 checks once the header links to it |
| Skills in real Claude Code sessions, one request each, skill never named ** | 3 of 3 picked the right skill and finished with passing checks |
| Hooks in a real Claude Code session ** | the session-start hook ran; the stop hook blocked a type error, and the agent fixed it |
| Credential scan ** | a planted AWS key is refused at commit |

Results for the Rust backend on 27 December 2026, after the same changes, on an Apple M5 against a local Postgres 17. The row marked * is from 26 December, before the design system:

| Test | Result |
|---|---|
| Fresh project, `make verify-fast` | 15 checks pass; 23.9 s with every check run while Python was tested too, under a second when nothing changed |
| Fresh project with proofs, `make verify` | 26 checks pass, in about 3.5 minutes the first time and in about half a minute to a minute after that, with the proofs skipped because the rules had not changed |
| The same run, repeated | Two of the first three full runs failed because Chrome could not take a picture for up to two minutes, also of pages that had not changed. Five runs of the version before this one and five of this one, in turns, then all passed. The cause is not known |
| Planted mistakes | 111 of 111 caught, 11 of them in the proofs |
| Hooks, the design system, isolation, `copier update` | 22 of 22, 17 of 17, 7 of 7, 8 of 8 |
| Skipping unchanged checks | 11 of 11 without proofs. The part about proofs was not run again |
| `make feature name=invoices` * | passes every check of that day once the header links to it |

## Not tested yet

- The `product-ux` and `design-taste` skills, and the new steps in `design-system`, `build-feature` and `review-ui`, in a real Claude Code or Codex session. The commands they use are tested; whether an agent picks and follows them is not. The step for Sutra was tried by hand once.
- The `design-system` skill as it was before that, beyond one trial project, which used Claude Code and Python.
- `/cd` in a real Claude Code session: that `make doctor` warns before it and stops warning after it. The hooks and `make doctor` were tested with sample session IDs. With Rust, `make doctor` does not look for this yet, and the hooks were not run again after this change.
- A real browser freeze, as opposed to a planted one, being recognised and run again. None happened during the tests after this was built. The words of the one real freeze that was kept are recognised. With Rust, none of this is built yet, and the shared changes to the picture time limit and the Playwright report were not run.
- The logo step and `pick=shown` as an agent would use them. A logo was put in the header, the guide and the browser tab by hand once, and every frontend check passed. The changed frontend was not run with Rust.
- The skills beyond one request each, and the edit hook in a real session. The edit hook was run by hand with sample input.
- What opens in the design guide, in the self-tests. The sample guide has no dialog, menu or select. It was tried by hand with one of each, and with text too pale to read in a dialog, which failed as it should.
- Dark mode in the screens. The design guide is scanned in dark at both widths, but nothing in the sample screens turns dark mode on, so no scan covers them in dark.
- The GitHub Actions workflows inside a generated project, including `diff-check`, and `scripts/github_ruleset.sh`. They have never run.
- Changed-line coverage, the migration SQL report and the weekly reports. Written, not run.
- Windows. The ast-grep call in `frontend/package.json` uses a path that will not work on Windows.

## Licence

[MIT](LICENSE).

## Credit

The approach comes from Lauren Tan's (poteto) talk ["All Code Is Slop (Except Mine)"](https://youtu.be/O_zcc6Xl12g) on the AI Engineer channel, and Cursor's [pstack](https://github.com/cursor/plugins/tree/main/pstack) plugin: turn every correction into a deterministic check, and make the agent prove its work by running the real thing.

The design detector and much of the thinking behind `review-ui` come from [impeccable](https://github.com/pbakaus/impeccable) (Apache-2.0). `add-check` follows pstack's `correct` skill (MIT).
