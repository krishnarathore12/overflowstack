<p align="center">
  <img src="assets/logo.svg" width="88" alt="The overflowstack logo: three white lines on a blue tile, stacked and bending up in the middle">
</p>

<h1 align="center">overflowstack</h1>

<p align="center"><a href="https://overflowstack.vercel.app">overflowstack.vercel.app</a></p>

A [Copier](https://copier.readthedocs.io) template for a new web project: React and TypeScript on the front, FastAPI with Postgres on the back, and a set of checks that a coding agent has to pass before its work counts as done.

The idea is simple. An agent saying "done" and a green test run are both weak evidence. So every rule in this template is a check that runs by itself, fails with a message that says what to do, and cannot be switched off without a person seeing it.

## Start a project

Copy the prompt on [the website](https://overflowstack.vercel.app) into your coding agent, or do it yourself:

```bash
uvx copier copy gh:krishnarathore12/overflowstack my-app   # or a local path to this folder
cd my-app
make setup      # git, dependencies, git hooks, database, API types, first commit
make doctor     # confirms the setup is complete
make verify     # every check
```

Then ask the agent for a design system and approve it, before the first feature. `make feature` refuses until you do. The project starts with a finished look, which you can see at `/design` after `make dev`: keep it, or choose your own colours, font, corners, motion and row height. See [The design system](#the-design-system).

You need `git`, `make`, [`uv`](https://docs.astral.sh/uv/), Node 26 with `pnpm`, `jq`, `gitleaks`, and Postgres (Docker Compose, or any server at `DATABASE_URL`).

Copier uses the newest [release](https://github.com/krishnarathore12/overflowstack/releases). Add `--vcs-ref=HEAD` for changes that are not released yet.

Later, `uvx copier update` pulls the checks of a newer release into the project. It leaves your app's own files alone, its look included, and `make template-news` lists what is new for them. The checks of motion, the focus outline, the colours in use and busy buttons start only once `index.css` has `--motion-quick`, so an older look keeps passing until you take the new one. The diff check refuses a change that takes that line out.

The backend is Python. An earlier version also offered Rust, with proofs in Lean. It was removed on 29 December 2026, and commit `2af2b73` is the last one that has it. Copier refuses to make or update a Rust project now.

## Bring in a project you already have

The old app keeps working while you clean it up, one feature at a time.

| Step | What happens |
|---|---|
| 1. Move it in | The [`adopt`](skills/adopt/SKILL.md) skill puts the old app in folders named `old`, beside the new structure. It needs FastAPI, React with Vite, and Postgres. Give your agent the link, or use the prompt on the website |
| 2. Count the old problems | `make baseline` records the problems the project already has. Ten checks then fail only on new ones, and the counts can only go down. `make debt` lists what is left |
| 3. Refactor one feature | The `refactor` skill first records what the feature does, with browser tests, API tests and pictures, in one pull request. The next one changes the code. On a `refactor/` branch, the diff check fails if a recorded test, an answer of the API or the database changes |

The first baseline, or a higher one after a template update, needs the `ratchet-override` label from a person.

## What a generated project contains

| Part | Tools |
|---|---|
| Frontend | React 19, Vite 8, TypeScript 7, Tailwind 4, shadcn/ui, TanStack Router, TanStack Query, React Hook Form, Zod, pnpm |
| Backend | Python 3.13, FastAPI, Pydantic 2, SQLAlchemy 2 (typed), psycopg 3, Alembic, structlog, uv |
| Database | Postgres 17 |
| Frontend checks | oxlint (type-aware, with accessibility rules), `tsc -b`, Prettier, Vitest, Testing Library, Playwright, knip, ast-grep |
| Design checks | thirteen ast-grep rules, a short list of the layout classes a screen may use, a check of the design system itself and of how its components move, [impeccable](https://github.com/pbakaus/impeccable)'s detector on the source and on the rendered page, and a check that measures the rendered page for broken layout |
| Backend checks | Ruff, mypy strict, import-linter, pytest, pytest-alembic, Schemathesis, deptry |
| Across both | generated API types (openapi-typescript), a route tree check, a layout check, a no-comments check, a diff check |

## When the checks run

| When | What runs |
|---|---|
| After each edit by Claude Code | formatter, linter, no-comments check and design check on the edited file |
| When Claude Code finishes a turn | `make verify-fast` if files changed, committed or not; a failure sends the agent back to fix it, up to four times |
| `git commit` | credential scan and `make verify-fast`. Refused if the files in the folder differ from what is staged, except for a page's `brief.md` that still waits for approval |
| `git push` | `make verify`. Refused if the folder differs from the commit being pushed |
| Pull request | `make verify`, changed-line coverage, the diff check from `main`, and a summary for the human who merges |

Claude Code runs the first two only when its session is in the project's folder. A session that started somewhere else, such as the one that created the project, needs `/cd <folder>` first, and only you can type that. It needs Claude Code 2.1.345 or later. `make doctor` warns when the hooks have not run in the current session.

`make verify-fast` runs 16 checks and needs no database. `make verify` runs 24, including database tests, migration tests, API fuzzing, browser tests and the design guide. The guide needs no database, so it runs beside the other browser tests, on the same build.

When everything passes, `make verify` ends with "No check can tell if a screen is good", and names the pages that changed since you approved them. That is a note, not a failure.

## Four ideas that shape it

- **Rules live in checks, not documents.** `AGENTS.md` is two lines and a check fails if it grows. A new rule becomes a lint rule, a type, a test, or a script's failure message.
- **Folders are named by feature.** `backend/app/features/notes/` and `frontend/src/features/notes/` hold everything about notes. `make feature name=invoices` creates both sides from the sample. Names can have several words, such as `line_items`. The sample is in `scripts/sample/`, apart from the app, so changing the app's own notes changes no later feature, and `copier update` can improve it.
- **The sample does not have to stay.** Once a project has a real feature, `make remove-notes` deletes notes: the page, the API, the table, the header link and the tests. The app then opens the real feature, and `make feature` keeps working. It refuses while something still uses notes, or while a change would be lost.
- **The agent cannot lower the bar unnoticed.** The diff check compares a change with `main` and fails on new suppressions, skipped, deleted or emptied tests, lint rules turned off, looser limits, edited old migrations and new migrations that delete data. On a pull request it runs a second time from `main`'s own copy, so a change cannot rewrite its own judge, and there any change to a check fails too. A person accepts an exception with the `ratchet-override` label. GitHub cannot tell you from an agent that uses your account, so Claude Code is told not to touch that label.

## When you want the exception

Sometimes you want what a check refuses: an old test can go, or a card may have outlined rows. Say so, and the agent writes it down:

```bash
make accept rule=nested-cards where="#answers" reason="Outlined answer rows, approved in the drawing"
```

- Each failure of the diff check prints its own `make accept` command. A design problem on a page is named with its rule and its place. `make accept` alone lists what can be accepted now.
- It adds one entry to `accepted.json`: one rule, in one place on one page or in one file, with your reason and the date. The diff check and the design scan of the rendered pages read that file. The same problem in a second place still fails, and so does a second suppression in the same file. A place on a page needs an `id`, or the exception could move to something else when the page changes.
- Claude Code asks you before it runs the command or edits the file. On a pull request, a new entry needs the `ratchet-override` label once. After the merge it needs none.
- An entry that no longer matches anything fails, so old excuses do not pile up. An exception for a deleted test or a suppression is used up by its merge: it allows nothing later, and the next `make accept` clears it.
- Credentials, migrations that lose data and edited old migrations are never accepted this way, not even by hand. The same goes for acceptance tests and for pictures from before a refactor.

## The design system

Each project builds its own design system from shadcn components before it builds screens. Screens then use only that, so a change of look happens in one place, and an agent cannot add custom UI to the screen it is editing.

| Layer | Where | What it holds |
|---|---|---|
| Tokens | `frontend/src/index.css` | Colours for light and dark, type, radius, depth, motion and row height. Tailwind's own colours are switched off |
| Components | `frontend/src/components/ui/` | shadcn components, tuned to the project, and nothing shadcn does not have |
| Patterns | `frontend/src/components/patterns/` | What the product repeats, such as a page header |
| Screens | `frontend/src/features/`, `frontend/src/routes/` | Arrangement only: flex, grid, gap, padding and width. No colour, font, border, radius or shadow |

The design guide, at `/design` in the running app, shows every component and pattern in each state, and each pattern a second time inside a card, unless it is as wide as the page. Nothing links to it. A check fails when a component or pattern is missing from it. The guide has a check of its own, `design-guide`. It scans the whole guide at both widths, in light and dark, and opens each dialog, menu and select on a desktop in light and on a phone in dark. A menu that is wrong only on a phone in light, or only on a desktop in dark, is missed. Nothing on the page may jump while one opens, and on the desktop, where less motion is asked for, nothing may move or change size. The check also measures the colours in use, text at 4.5 to 1 and chart colours and the focus ring at 3 to 1, and moves through the guide with the Tab key, in normal colours and in high contrast, to find an outline on every control. The template owns this test, in `frontend/guide-test.ts`, so an update improves it.

Building it starts with a choice you make by looking, not by reading names of colours:

```bash
make looks fonts="geist mona-sans host-grotesk" chars="₹"   # the agent has written three palettes; you try every mix
make looks pick=shown                                       # keep the look on your screen
make looks pick="Cobalt, Mona Sans, Square, Calm, Normal"   # or name a mix
```

The first command puts a small bar at the bottom of the running app. It switches colours, font, corners, motion, row height, and light or dark on every page. It refuses a palette with text that is hard to read or a colour left out, and a font that lacks a character you need or whose numbers do not line up in a table. The bar saves what your page shows, so "I like the blue one" is enough: `pick=shown` keeps those colours, font, corners, motion and row height. With two tabs open, the one you used last counts. If the choices have changed since, it refuses. The second command writes your choice to `index.css`, installs that one font, and removes the bar. `make looks pick=none` keeps the look you had. The bar never reaches the finished build.

- `make component name="select pagination"` adds components from shadcn. A new component often brings stock copies of ones you already tuned, such as `button`. The command puts yours back, lists what is new, and fails until the type check passes. It gives the new files our focus outline and speeds in place of shadcn's soft ring, `transition-all` and times, lets a progress bar glide, makes a tooltip wait 500 ms, and prints what it changed.
- `make design-approved` records in `app.json` that you approved the design system. Until then, `make feature` refuses. `make design-approved stock=1` keeps the starting look on purpose. Claude Code asks you before running it, and the pull request summary lists the change.
- A new project has `success` and `warning` colours beside `destructive`, readable as text and on their own tint, in light and dark. A palette needs 20 colours for each; the 13 for sidebars and charts are filled in from them. Pages are 1024 px wide, enough for a table, and paragraphs, list rows, form fields and cards stop at a readable width.
- Motion has three speeds and two curves in `index.css`: 100 ms for hover and press, 150 ms for menus and fades, 250 ms for panels and what changes place or size. With less motion asked for, nothing moves or grows, and colours and fades stay. Components may not use `transition-all`, `ease-in` or a time written by hand. A button that saves takes `busy`, not `disabled`: it keeps its width and the focus, ignores a second press, and shows a spinner once the answer takes longer than 300 ms. A list that loads shows `RowListLoading`, with the same panel and rows, after a second. Numbers in tables and rows have digits of equal width. The browser test of the sample checks that nothing jumps while the notes load slowly.
- Every project starts Calm, with the 250 ms above and a pressed button that sinks 1 px. Lively takes 400 ms with a small spring, and a pressed button shrinks a little. Still moves nothing. A computer that asks for less motion always gets Still. Rows are Normal, 12 px above and below, or Compact, 6 px; buttons and fields keep their height. A project made before this has neither token, so the bar leaves them out.
- `ScrollBox` holds a list that scrolls inside a card or a dialog. Its edges fade where there is more, and it can be reached with Tab.
- Depth has four levels: fields are sunk in, then the page, raised panels, and floating menus. Each has its own shade and shadow, mixed from the palette, so a new palette keeps them. In the dark, a higher level is lighter.
- Lists are made of rows. A row that was just added opens and shows a grey tint that fades, so you see where it went. A removed row keeps its place and its height, says "Buy milk removed" and offers Undo, with no message that closes by itself. A row or card whose title is an `OpenLink` opens from anywhere on it, and its other buttons still work. A total with its name is a `Stat`. The sample that `make feature` copies removes with Undo: the server fills a `removed_at` column and can restore the row, and removed rows stay until the project decides how long.
- Icons come from `src/components/icons.tsx`, which passes on the [Lucide](https://lucide.dev) icons the app uses. Everything else takes them from there, and a check says so, so another icon set means changing one file. shadcn's own components keep the icons they come with. Buttons, search fields, field errors, statuses, and empty and error states have them, and so does the sample that `make feature` copies.
- If you have a logo, the `design-system` skill puts it in the header, the guide and the browser tab. It never draws one unless you ask.
- Lint rules stop hand-made controls, UI libraries, inline styles and look classes in screens. Their messages say which layer to change instead. A screen may use only the classes on a list of layout classes, in `frontend/own-look.ts`.
- The scan of the rendered page says where each problem is, such as `nested-cards: Card inside card, at #answers`. It also measures the page, and fails on a drawing shown much smaller than it asks for, text that runs out of its box, text cut off without an ellipsis, and text on top of other text.
- A project made before this has no `"design"` value in `app.json`, and is never blocked.

The `design-system` skill covers the judgment: agreeing a direction with you, tuning the components, and showing you pictures before the first screen.

## The screen comes first

A new page starts with what it is for, then the real screen with made-up data. The database and API come after you have approved it, so a change of mind costs no backend work.

| Step | The agent | You |
|---|---|---|
| 1. Purpose | Writes who opens the page, what they decide and what to leave out, in `design/refunds/brief.md` | Approve |
| 2. Screen | Builds the real screen from your design system, fed by one file, `sample.ts` | Open `/refunds`, `/refunds#empty` and `/refunds#error`, then approve |
| 3. Keep it | `make screen-approved name=refunds` saves the pictures beside the brief: with data, empty and failed, on a desktop and a phone | Claude Code asks you first |
| 4. The rest | Builds the database and API, and deletes `sample.ts` | |
| 5. Compare | `make screen name=refunds` puts the finished screen beside those pictures and lists what differs | See any difference |

The pictures come from the page's own browser test, at full height. So a finished page can be approved in the same way, without going back to made-up data, and the next change shows old and new side by side. While a page is on made-up data, its test needs no database and no API. Pictures taken on another computer or in another browser are not compared, and `make verify` says so.

`make verify` fails while a `sample.ts` is left, so made-up data cannot ship. The quick checks allow it, so the agent can stop and wait for you. The brief and the pictures are ordinary files in git, and the pull request summary lists new pictures. Small changes skip all of this, and you can say "skip the brief".

If the agent runs inside Sutra, a terminal app with a design canvas, it draws two or three layouts there first. `make canvas name=refunds` prepares `design/refunds.design`: one empty screen with the app's header, the project's stylesheet and fonts, and the HTML of every component in the design guide, with each dialog, menu and select open. Running it again adds the style of every class the drawings use, also ones the app has never used, and names any class that has no style. It never changes a drawing. Outside Sutra the agent skips that step.

## When something breaks

Every response carries a request ID. The error screens show it, and the backend logs one line per request under it: route, status, time and number of database queries. `make logs errors=1` or `make logs request=<id>` shows what happened, with library frames cut from the traceback. A failed browser test prints the backend's side of that test, so an agent sees the line that crashed and not only the button that did nothing. The output ends with one line for each failed test, and one for each place the design scan complained about.

Sometimes Chrome itself freezes, and that looks like a broken app. `make verify` tells the two apart. If every failed test froze, while taking a picture or while closing the browser, only those tests run once more, in a new browser. A pass then says "The browser froze in 2 tests, and they passed the second time". A second freeze fails with "The browser froze. This is not a design problem". If anything else failed too, nothing is run again.

Each address is a file in `frontend/src/routes/`. Every route gets the shared loading, error and not-found screens, and its page number and filters live in the address, checked by a Zod schema.

## Side by side

`make setup` writes a `.env` with ports, a database password and a container name that belong to that folder alone. Two projects, or two git worktrees with an agent in each, can run at the same time without touching each other's data. There is no shared default database: without a `.env` or a `DATABASE_URL`, the app stops and says so. If `DATABASE_URL` is set when you run `make setup`, the project uses that server instead.

## Skills

Claude Code and Codex share these skills in every generated project. Each folder under `.agents/skills/` links to its source in `.claude/skills/`.

| Skill | What it does |
|---|---|
| `add-check` | Turns a correction into a check, and proves it by planting the mistake |
| `build-feature` | Takes a request to a screen you approve, with made-up data, and then to the database and API behind it |
| `design-system` | Lets you choose colours, font, corners, motion and row height in the running app, builds the design system before the first screen, and puts every later change of look, and every missing component, into it |
| `design-taste` | Applies the rules in `design/taste.md` to every look and screen, and adds to them when you say "learn from this". Sixteen rules come with it; they are yours to change |
| `product-ux` | Finds out who opens a page and what they decide there, writes it on one page, and waits for your approval |
| `refactor` | Cleans up a feature that already works, without changing what it does: one pull request records it, the next changes the code |
| `review-ui` | Opens pictures of the rendered screens, compares them with the ones you approved, and fixes what no detector sees |

Both agents can select a skill from the request. In Codex, you can also name one directly with `$add-check`, `$build-feature`, `$design-system`, `$design-taste`, `$product-ux`, `$refactor`, or `$review-ui`. A check keeps the skills short and confirms that the commands they mention exist. The edit and end-of-turn hooks are specific to Claude Code. `make setup` also links the skill that ships inside FastAPI for Claude Code.

Two more are worth installing for yourself, in `~/.claude/skills`: [shadcn/ui](https://ui.shadcn.com/docs/skills) and [Supabase's Postgres practices](https://github.com/supabase/agent-skills).

## Repository layout

```
copier.yml       questions, and which files a project owns after the first copy
template/        the project that gets generated
skills/adopt/    the skill that brings an existing project in
tests/run.py     self-tests for the template
site/            the companion website (Vite, React, TypeScript, shadcn/ui); `pnpm --dir site install && pnpm --dir site dev`
```

The words on the website are drawn as shapes, so that they bend with the lines. After changing them in `site/scripts/hero_art.py`, run `uv run site/scripts/hero_art.py`.

After a change to notes in `template/`, run `tests/run.py sample --write`, so that `make feature` copies the same thing.

Do not install dependencies inside `template/`. Copier copies that folder as it is on disk, so a stray `node_modules` or `.venv` breaks generation. Work in a generated copy instead.

## Self-tests

If your clone has the release tags, `generate` builds the newest release and not your changes. Commit them, then run the tests in a copy made with `git clone --no-tags`.

```bash
uv run --no-project --python 3.13 python tests/run.py generate /tmp/probe
uv run --no-project --python 3.13 python tests/run.py green /tmp/probe      # a fresh project passes
uv run --no-project --python 3.13 python tests/run.py canaries /tmp/probe   # every planted mistake is caught
uv run --no-project --python 3.13 python tests/run.py hooks /tmp/probe      # hook scripts behave
uv run --no-project --python 3.13 python tests/run.py cache /tmp/probe      # skipping unchanged checks never hides a change
uv run --no-project --python 3.13 python tests/run.py design /tmp/probe     # the design gate, the guide's own check and `make component`; needs the network for shadcn
uv run --no-project --python 3.13 python tests/run.py looks /tmp/probe      # `make looks`: what it refuses, and what a pick writes; needs the network for fonts
uv run --no-project --python 3.13 python tests/run.py screens /tmp/probe    # approving a page, finished or on made-up data, and the switch to real data
uv run --no-project --python 3.13 python tests/run.py canvas /tmp/probe     # `make canvas`: styles for new classes, open parts, and drawings that stay as they are; needs the network for shadcn
uv run --no-project --python 3.13 python tests/run.py freezes /tmp/probe    # a frozen browser is told apart from a broken app
uv run --no-project --python 3.13 python tests/run.py gates /tmp/probe      # the commit, push, stop and pull request gates cannot be walked around; `make accept`
uv run --no-project --python 3.13 python tests/run.py baseline /tmp/probe   # old problems are allowed, and no new ones
uv run --no-project --python 3.13 python tests/run.py refactor /tmp/probe   # a refactor keeps what the feature did
uv run --no-project --python 3.13 python tests/run.py features /tmp/probe   # `make feature` with two-word, irregular and refused names
uv run --no-project --python 3.13 python tests/run.py remove /tmp/probe     # notes can be deleted, and `make feature` still works
uv run --no-project --python 3.13 python tests/run.py sample                # the sample is the same as notes in the app; --write copies it over
uv run --no-project --python 3.13 python tests/run.py isolation             # two projects never share a database or a port
uv run --no-project --python 3.13 python tests/run.py update                # an update leaves no conflicts
```

Results on 2 January 2027, for this version, on an Apple-silicon Mac. The marked rows were not run again: ** are from 15 December, * from 23 December and *** from 30 December. The same self-tests run on GitHub, on Linux, for every pull request:

| Test | Result |
|---|---|
| Fresh project, `make verify-fast` *** | 16 checks pass; 4.5 to 8.2 s with every check run, 3.3 s after a backend edit, 4.5 s after a frontend edit, 0.2 to 0.4 s when nothing changed |
| Fresh project, `make verify` | 24 checks pass: 47 s the first time, 29 s after that. Before this version it was 39 s and 23 s, with fewer tests of the sample and the design guide. The design guide takes 15 s of the first run, beside the browser tests, which take 30 s. It never skips a check |
| A real project with 24 components and 14 patterns, `make verify` *** | 84 s. Before this version it was 174 s, because the design guide ran after the other browser tests and opened each menu four times |
| Skipping unchanged checks *** | 9 of 9 behaviours: every planted mistake in the quick checks still fails right after a skipped, passing run |
| Planted mistakes | 122 of 122 caught, each by the check that owns it, on GitHub |
| Commit, push, stop and pull request gates (`gates`) | 33 of 33 behaviours: hidden changes are refused, a draft brief does not block a commit, and a change that switches off its own diff check is still caught. An accepted deletion can be committed, one more deletion is refused, an entry written by hand fails on the pull request without the label, and lost data, an edited migration and a credential cannot be accepted. Taking `--motion-quick` out of `index.css`, which would stop the checks of motion and focus, is refused |
| Feature names (`features`) | 8 of 8 behaviours: `line_items` and `categories` pass every check once the header links to them, and `returns`, `cases`, `links` and `news` are refused. |
| Hook scripts, fed sample input | 32 of 32 behaviours, with `make doctor` noticing that they have not run |
| The design system (`design`) | 28 of 28 behaviours: the guide and the other browser tests share one build, each menu opens on a desktop in light and on a phone in dark, a design problem can be accepted in one place and not in a second, layout and plain words pass, `make component` keeps your files, reports the type check and fits eight new components to the outline and the speeds, `make feature` waits for approval, a cream background passes the rendered scan, a table with six columns fits a new project, and form fields and cards are as wide as a line of text |
| Choosing a look (`looks`) | 51 of 51 behaviours: hard-to-read palettes, missing colours and unsuitable fonts are refused, being offline changes nothing, a pick is written without harming a customised `index.css`, and nothing of the bar reaches the build. A palette of 20 colours is enough, hard-to-read status colours are refused, and `pick=shown`, driven through the real bar in a browser, writes the look on the screen |
| Screens and their approval (`screens`) | 17 of 17 behaviours: a page on made-up data passes the quick checks, fails `make verify`, and can be approved without a database; a finished page is approved from its browser test; the next change is named and shown beside the approved pictures; and every check passes after the switch to the real API, with the page still as it was approved |
| Deleting notes (`remove`) | 15 of 15 behaviours: every check passes without notes, `make feature` then makes a feature that passes every check, and notes that became a real feature, or a migration that drops more than its table, are still refused |
| Drawing screens (`canvas`) | 9 of 9 behaviours: classes the app has never used show up in a drawing, a class without a style is named, an open dialog, menu and select are saved as HTML, and running it again changes no drawing |
| A frozen browser (`freezes`) *** | 11 of 11 behaviours: a page that locks up once passes the second time and `make verify` says so; one that locks up every time, a design problem, and a freeze beside a real failure all fail. The freezes were planted |
| Old problems (`baseline`) | 28 of 28 behaviours: the problems a project already has are allowed, a new one fails, and the counts only go down |
| Refactoring (`refactor`) | 23 of 23 behaviours: on a `refactor/` branch, a change to a recorded test, an answer of the API, a picture from before or the database is refused |
| `copier update` between made-up versions (`update`) | 26 of 26 behaviours: no conflict markers, the app's own files are left alone, the sample that `make feature` copies and the test of the design guide are improved, and a Rust project is refused and left as it is. A Python project made before Rust was removed also updates without a conflict |
| Two projects side by side *** | 7 of 7 isolation behaviours |
| Two projects, each with its own Docker Postgres * | both pass all 21 checks at the same time, and a note saved in one does not appear in the other |
| `make setup` then `make doctor` * | works, and is safe to run again |
| `git commit` and `git push` hooks ** | a bad commit is refused; a good push runs every check |
| `make feature name=invoices` * | passes all 21 checks once the header links to it |
| Skills in real Claude Code sessions, one request each, skill never named ** | 3 of 3 picked the right skill and finished with passing checks |
| Hooks in a real Claude Code session ** | the session-start hook ran; the stop hook blocked a type error, and the agent fixed it |
| Credential scan ** | a planted AWS key is refused at commit |

## Not tested yet

- The `product-ux` and `design-taste` skills, and the new steps in `design-system`, `build-feature` and `review-ui`, in a real Claude Code or Codex session. The commands they use are tested; whether an agent picks and follows them is not. The step for Sutra was tried by hand once.
- The `design-system` skill as it was before that, beyond one trial project, which used Claude Code and Python.
- `/cd` in a real Claude Code session: that `make doctor` warns before it and stops warning after it. The hooks and `make doctor` were tested with sample session IDs.
- The `refactor` skill in a real session, and the `adopt` skill from start to end in its present form. An agent followed an earlier version of `adopt` on a small project and all 22 checks passed; the gaps it found were fixed after that.
- `make canvas` as an agent would use it. Two layouts and a dialog were drawn by hand from its parts, and they looked right in Sutra.
- A real browser freeze, as opposed to a planted one, being recognised and run again. None happened during the tests after this was built. The words of the one real freeze that was kept are recognised.
- The logo step and `pick=shown` as an agent would use them. A logo was put in the header, the guide and the browser tab by hand once, and every frontend check passed.
- The skills beyond one request each, and the edit hook in a real session. The edit hook was run by hand with sample input.
- `make accept` in a real Claude Code session: that it asks you first. The setting is there, and the tests check that it is.
- The layout check beyond the sample and one real project. It found nothing wrong on their pages, and it finds each planted mistake. It reads only text and drawings in the page, so a broken photo or a chart drawn on a canvas is not seen.
- Pictures approved on one computer and compared on another. They are not compared, on purpose.
- Dark mode in the screens. The design guide is scanned in dark at both widths, but nothing in the sample screens turns dark mode on, so no scan covers them in dark.
- The GitHub Actions workflows inside a generated project, including `diff-check`, and `scripts/github_ruleset.sh`. They have never run.
- Changed-line coverage, the migration SQL report and the weekly reports. Written, not run.
- Safari, Firefox and a real phone. The browser tests use Chromium, at the width of a desktop and of a phone. `ScrollBox` has no `tabindex`, because the lint rules refuse one on a region; Chromium and Firefox let Tab reach a box that scrolls by themselves, and Safari does not.
- Lively and Still as a person sees them. The tests read the speeds and the press from the page, and check that less motion wins; nobody has judged the spring by eye yet.
- Windows. The ast-grep call in `frontend/package.json` uses a path that will not work on Windows.

## Licence

[MIT](LICENSE).

## Credit

The approach comes from Lauren Tan's (poteto) talk ["All Code Is Slop (Except Mine)"](https://youtu.be/O_zcc6Xl12g) on the AI Engineer channel, and Cursor's [pstack](https://github.com/cursor/plugins/tree/main/pstack) plugin: turn every correction into a deterministic check, and make the agent prove its work by running the real thing.

The design detector and much of the thinking behind `review-ui` come from [impeccable](https://github.com/pbakaus/impeccable) (Apache-2.0). `add-check` follows pstack's `correct` skill (MIT).
