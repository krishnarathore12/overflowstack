# Plan: a Rust backend option with Lean proofs

Status: phases 0 to 6 and the `prove` skill are built on the `rust-backend` branch, 26 December 2026. Not released.

What the pilot measured, on an Apple M5:

| Question | Answer |
|---|---|
| Rust and frontend checks after a one-line backend edit | 4 to 9 s (limit: 10 s) |
| Quick run with nothing changed | about 0.4 s |
| Warm `make verify` | 26 s without proofs, 62 s with them (limit: 90 s) |
| First `make verify` in a new project | 83 s without proofs, 130 s with them |
| Hax on the paging rules | Works. The rules still build on stable Rust |
| The three claims | Proved, using only Lean's three standard axioms |
| Lean and Hax on disk | about 5 GB for the tools and 2.2 GB for the libraries, shared by all projects |

What changed from the plan:

- **Lean is a separate question, `proofs`, and off by default.** The plan said to split it if setup proved too heavy. The first setup downloads several GB.
- The Lean libraries live in `~/.cache/overflowstack` and are shared, so a second project or worktree adds almost nothing.
- `lean-proofs` does not use `--wfail`, which fails on warnings inside Hax's own library. It lists the axioms behind each claim instead.
- `make feature` also copies the sample's migration.
- There is no `scripts/project/` folder. A project's own check is any command in `verify.project.json`.
- Rust 1.99 was already installed on this Mac. The plan said it was not.

- `hax.toml` translates the whole `rules` crate. Naming only `rules::paging` would have left every new rule file unproved without a word.
- `lean-proofs` builds every file in `Verification/`, so a broken proof fails even when no claim uses it yet.

The title rule was compared on 83,488 titles: every character up to U+FFFF, and 20,000 random titles. The form sent none that either API refuses. The form trims first, so it also accepts 200 characters with spaces around them.

The `prove` skill was tried once, by a fresh agent, on a discount rule. It proved the rule and stopped to ask for the claim, as it should. That took about 16 minutes. The skill was then made clearer in the places where the agent lost time, and has not been tried again since.

Still open: `rules-parity` from phase 7, the site, `lake comparator` in CI, and a release. The CI workflows have never run.

## Goal

1. Let a new project choose a Rust backend. FastAPI stays the default.
2. Give the Rust backend checks as strict as the Python ones.
3. Prove the backend's business rules in Lean, on a translation of the Rust code that ships.

The scripts behind the checks are Rust too, so a Rust project contains no Python code.

The frontend, the browser tests and the way an agent works (`make verify-fast`, `make verify`, the hooks) stay the same for both backends.

## What is in and out

| In | Out |
|---|---|
| `backend: python` or `rust`, asked once when a project is created | Converting an existing Python project to Rust |
| The notes sample, rewritten in Rust with the same API | Proving handlers, SQL or async code. Aeneas, which Hax uses, does not support concurrency |
| The 13 Python scripts, rewritten in Rust for Rust projects | Changing the scripts in Python projects |
| Lean proofs of one small `rules` package | Lean proofs for the Python backend |
| | Cedar for permissions. Add it with the first feature that has users (see "Later") |

## The tools

| Job | Tool | Version seen, December 2026 |
|---|---|---|
| Web framework | Axum on Tokio | 0.8.9 |
| Database and migrations | SQLx | 0.9.1 |
| API description | utoipa, utoipa-axum | 6.0.0, 0.3.0 |
| Input validation | garde | 0.23.0 |
| Logs | tracing | 0.1.45 |
| Tests | cargo-nextest, proptest | 0.9.154, 1.12.0 |
| Coverage, unused packages, dependency rules | cargo-llvm-cov, cargo-shear, cargo-deny | 0.9.4, 1.14.1, 0.22.3 |
| Rust to Lean | Hax, which pins Aeneas and Lean 4.36.0 | 0.5.1 |

Pin exact versions of Hax and Lean. Hax is the least proven tool here. It runs only in the checks, so if it breaks, the live app is not affected.

## How the Rust backend is laid out

```
backend/
  Cargo.toml               workspace, shared lint settings
  rust-toolchain.toml      pinned stable Rust
  clippy.toml  deny.toml   rules, owned by the template
  hax.toml                 which code goes to Lean, and pinned tool versions
  openapi.json             generated, as today
  .sqlx/                   saved query details, so quick checks need no database
  migrations/              one .up.sql and one .down.sql per change
  crates/
    api/                   the program: routes, OpenAPI, start-up
    shared/                database, errors, logs, paging, settings
    rules/                 pure business rules: no database, web or async
    features/notes/        one package per feature
  proofs/
    (generated)            Lean translation of rules/, never edited by hand
    (proofs)               written by the agent
    acceptance/            the claims, owned by you
scripts/
  Cargo.toml               its own workspace, separate from backend/
  src/                     the check runner and the other scripts, owned by the template
  project/                 checks this project adds for itself
```

The exact folder names under `proofs/` depend on Hax and are settled in the pilot.

A package can only use what its `Cargo.toml` lists, so the compiler does most of what import-linter does today. The shared package is not called `core`, because Rust already has a `core`.

## The first thing to prove: paging

Start with the page arithmetic in `app/core/pages.py`. It is whole numbers only, it is already in the sample, and it needs no text handling. Claims, in plain words:

- Every item appears on exactly one page, between page 1 and the last page.
- There are zero pages only when there are zero items.
- The offset cannot overflow for any page the API allows (up to 10,000).

This tests the toolchain; it is not where proofs pay off most. Status changes, money totals and ownership rules are, once a project has them. The title rule waits, because I found no confirmation that Hax handles text.

**How a claim stays yours.** Each file in `acceptance/` states a claim and points to the agent's proof of it. If the agent proves something weaker, Lean refuses to build. The diff check already fails on any change under `acceptance/`.

## The checks

15 quick checks (today 16) and 26 in full (today 21).

| Python check | Rust version | Quick or full |
|---|---|---|
| `backend-format` | `cargo fmt --check`, on `backend/` and `scripts/` | quick |
| `backend-lint` | Clippy on both, warnings are errors, `unsafe` forbidden, `unwrap` banned outside tests | quick |
| `backend-types` | Gone. Clippy compiles the code | |
| `backend-imports` | A command in `scripts/` that reads `cargo metadata`: features do not use each other, `shared` uses no feature, `rules` uses nothing | quick |
| `backend-tests-fast` | nextest, tests without a database | quick |
| `api-contract` | Same check; the API description comes from utoipa | quick |
| `no-comments-python` | `no-comments-rust`, with ast-grep, on `backend/` and `scripts/` | quick |
| `backend-tests` | nextest with `sqlx::test`, migrations up and down, coverage | full |
| `backend-unused-packages` | cargo-shear | full |
| New: `backend-queries` | `cargo sqlx prepare --check`: every compile-time query matches the real schema | full |
| New: `backend-dependencies` | cargo-deny: licences, banned packages and sources | full |
| New: `api-fuzz` | Schemathesis over HTTP. Today it is part of `backend-tests` | full |
| New: `lean-translation` | Fails when the saved Lean copy is not what Hax generates from the current Rust | full |
| New: `lean-proofs` | Builds the claims and proofs. Fails on `sorry` or an extra axiom | full |
| New: `rules-parity` | Random titles: the form (Zod), the API and Postgres must agree | full |

Known security holes go in the weekly report, as they do now. A newly published hole should not break an unrelated change.

The diff check learns the new ways to weaken a check:

- **Rust:** `#[allow]`, `#[expect]`, `#[ignore]`, `unsafe`, deleted `#[test]` functions.
- **Lean:** `sorry`, `admit`, `axiom`, `native_decide`, `implemented_by`, `extern`, `set_option debug.`. These apply to `.lean` files only.
- **Hax:** new `opaque` or `exclude` entries in `hax.toml`, because they leave code unproved.
- **Migrations:** `DROP`, `TRUNCATE` and `DELETE` in a new `.up.sql`.

## The scripts in Rust

The 13 Python scripts (1,925 lines) become one Rust program with a command for each. `make` commands keep their names, so agents and hooks notice no difference. The three short shell scripts stay as shell.

| Python script | In the Rust program |
|---|---|
| `verify.py` | The runner: same modes, same skipping of unchanged checks, same `.verify/` files, same messages. It lists the Rust checks |
| `ratchet.py` | The diff check, with the Rust, Lean and migration rules above |
| `structure.py`, `new_feature.py` | The Rust layout. `new_feature` also adds the feature to the `api` package |
| `environment.py` | Same ports and passwords, but writes `postgresql://`. Today's `postgresql+psycopg://` is SQLAlchemy's form |
| `db.py`, `e2e.py` | Use SQLx directly. Today both import SQLAlchemy and the app's Python settings |
| `contract.py`, `routes.py`, `logs.py`, `doctor.py` | Same jobs, with Rust tools and backtraces |
| `migration_report.py` | Simpler: the migrations are already SQL |
| `no_comments.py` | Gone. ast-grep does it |

Three rules for this program:

- **It builds separately from the backend.** Broken backend code must not stop the checker from running, and the two must not wait for each other's build.
- **`make` always runs it from its source.** Cargo rebuilds it when the source changes, for example after `copier update`, so an old copy never runs.
- **`make setup` builds it first.** The session-start hook has 30 seconds, and a first build could take longer.

**What still needs `uv`:** Schemathesis for `api-fuzz`, `copier update`, and the changed-line coverage step in CI. All three are outside tools run with `uvx`. `uv` fetches Python by itself, so nobody has to install or write Python.

## What else in the template assumes Python today

| File | Change |
|---|---|
| `copier.yml` | The question, the ignore lists (`target`, `.lake`), and which Rust files the project owns |
| `scripts/`, `verify.mk` | One version per backend. New in Rust: `make queries` and `make proofs` |
| `scripts/setup.sh` | Install the Rust and Lean tools, build the scripts, skip the FastAPI skill |
| `frontend/playwright.config.ts` | Starts `uvicorn`. Take the command from the browser test script instead |
| `.claude/hooks/post-edit.sh` | For `.rs`: format and no-comments only. Clippy is too slow for one edit |
| `verify.yml`, `weekly.yml` | Install Rust and Lean, with caching. Both call Python scripts directly today |
| `add-check`, `build-feature`, `README.md.jinja` | Name the right files. The example in `add-check` is a Python script |
| `tests/harness.py`, `tests/run.py` | Four places call a Python script directly. Go through `make` instead. The self-tests stay in Python, because they never reach a generated project |

**Tested:** one Copier template can hold both backends. Python stays in `backend/`, and Rust goes in a folder named `{% if backend == 'rust' %}backend{% endif %}`. `scripts/` would use the same method. In a small trial with Copier 9.19.2, each answer produced only its own files. A project made before the question existed updated cleanly and stayed on Python.

`openapi.json` and `schema.d.ts` are generated from the backend and will differ slightly, so each backend gets its own copy.

## Phases

Each phase after the pilot is one pull request and leaves both backends passing.

### Phase 0: fix the title rule

Separate from Rust, and worth doing whatever you decide. The form and the API disagree today: the form accepts a title with a NUL character and a title that is only U+0085, and the API rejects both. The form rejects a title that is only U+FEFF, and the API accepts it.

- Fix `schema.ts` and `schemas.py` so they agree, with tests.
- Correct `docs/reports/Lean proofs in overflowstack.md`. It says the form rejects 150 emoji. With Zod 4.6.7 it does not.

**Done when** both sides give the same answer for those titles.

### Phase 1: pilot, outside the template

One generated project in a temporary folder, with its backend replaced by hand: the notes API in Rust, plus the paging rules and their proofs. For the scripts, port only the check runner.

Measure and write down:

| Question | Why it matters |
|---|---|
| Quick run after a one-line backend edit | Today it is 1.7 s. This is the biggest risk |
| Do Clippy, tests and the API check wait for each other? | Cargo locks its build folder, and `verify.py` runs checks at the same time |
| First build of the scripts program, and how long `make fingerprint` takes after that | The hooks run it on every turn. Today a quick run with nothing changed takes 0.2 s |
| Can Hax translate the paging rules, and does the package still build on stable Rust? | The whole Lean part depends on it |
| Time for `lean-translation` and `lean-proofs`, cold and warm | Decides whether they are bearable on every push |
| Disk used by Rust, Lean and one project | Your Mac had 11 GB free today. Lean alone is a download of about 660 MB, and every worktree gets its own build folder |
| Does the existing frontend pass its browser tests unchanged? | Shows that the API really is the same |

**Go on if:**

- the quick run after a backend edit takes 10 s or less;
- a quick run with nothing changed stays under 1 s, which the self-tests already require;
- a warm `make verify` takes 90 s or less;
- all three paging claims are proved with no `sorry`.

These limits are my proposal. **If only Lean fails,** ship the Rust option without it and use random tests for the rules. **If the quick run fails,** stop: slow feedback defeats the point of the template.

### Phase 2: one way in

No Rust yet. Make the self-tests, the workflows and `playwright.config.ts` reach the scripts through `make` or a setting, never by a Python file name.

**Done when** the Python project passes every self-test exactly as before.

### Phase 3: the scripts in Rust

Write the Rust program. It is not offered to users yet.

- Port the runner first, then the diff check, then the rest.
- Run both versions on the same project. 30 of the 53 planted mistakes do not touch the backend, so both must catch them with the same message.
- Run the hook, skipping and isolation self-tests against the Rust version.

**Done when** both versions agree on all 30, and those self-tests pass.

### Phase 4: the Rust backend and its checks

- Add the Copier question, the Rust sample and every Rust check except the Lean ones and `rules-parity`.
- Match today's behaviour: request IDs, one log line per request with its query count, `make logs`, 405 and 422 answers, and a clear message when `.env` is missing.
- Quick checks set `SQLX_OFFLINE=true`, so they never touch a database. After changing a query, `make queries` updates `.sqlx/`.
- `make feature name=invoices` works.

**Done when** a fresh Rust project passes `make verify`, and the frontend's `src/features` and browser tests are the same files for both backends.

### Phase 5: guards and planted mistakes

- Teach the Rust diff check the Rust and migration rules above.
- 23 of the 53 planted mistakes touch the Python backend. Give each a Rust twin, or write down why it cannot happen in Rust. "Two migration heads" is one: SQLx keeps migrations in one ordered list.
- Add new ones: `unwrap` in a handler, a feature that uses another feature, a query that does not match the schema, `#[ignore]` on a test.
- Run every self-test for both backends in CI, as two parallel jobs.

**Done when** every planted mistake is caught for both backends.

### Phase 6: Lean

- Add `hax.toml`, `proofs/`, the three paging claims, `lean-translation` and `lean-proofs`.
- Add the Lean and Hax rules to the diff check, and deny agent edits to `acceptance/` in `.claude/settings.json`.
- In CI only, also run Lean's own `lake check` and `lake comparator`. Their sandbox works only on Linux.
- Planted mistakes: an unfinished proof, a new axiom, a weakened claim, a changed Rust rule without a new translation, and a paging bug (rounding down instead of up).

**Done when** the paging bug fails `lean-proofs`, and none of the five gets through.

### Phase 7: rules that live in several layers

- Move the title rule into `rules/` and use it in the API.
- Add `rules-parity`: a small test program answers from the Rust rule, and random titles compare it with Zod and with Postgres.

**Done when** changing the 200 limit in any one layer fails the check.

### Phase 8: skill, docs and release

- A `prove` skill: state the rule in one sentence, ask the user to approve the claim, prove it, and stop with the counterexample if it is false.
- Update the README, the site and the check counts. The site already shows the Rust, Tokio and Lean logos, and this makes them true.
- Say exactly what is proved: "These claims are proved for Hax's Lean translation of the Rust rules. The translation is trusted, and the rest of the app is tested, not proved."
- Tag a release.

**Done when** an agent has added one new rule with a proof, using only the skill.

## Risks

| Risk | What we do |
|---|---|
| Rust compile times make agents slow, and the scripts now compile too | Measured first, with a limit that stops the project |
| Hax changes quickly. It had two releases since November, and one was a breaking change | Pin it, and upgrade in its own pull request |
| Hax's translation is wrong. An outside review found gaps in its older F* route, though it did not test the Lean one | Ordinary tests cover the same rules, and the README says the translation is trusted |
| A claim is true but does not say what you meant | You own and read the claims. No check can do this |
| Two backends mean twice the upkeep, and now two copies of the scripts. Every fix to a script has to be made twice | One shared frontend, and the same self-tests run on both copies, so a fix made in only one is caught when a test covers it |
| No automatic migrations, as Alembic has | `backend-queries` catches many mismatches, and the up-and-down test catches broken migrations |

## Later

**Cedar for permissions.** Add it with the first feature that has users and owners. Use 4.16.0 or later, keep the policies in an `acceptance/` folder, and refuse any request where Cedar reports an error.

## Decisions needed

1. **Is Lean a separate question?** Recommended: no. Choosing Rust includes Lean, so there are two kinds of project to test, not three. Split it only if the pilot shows that setup is too heavy.
2. **Are 10 s and 90 s the right limits?** Recommended: yes. They are looser than today's 1.7 s and 24 s, because Rust has to compile.
3. **May the pilot install Rust, Lean and Hax on your Mac?** None of the three is installed. Free some disk space first.

## Not tested

- Any Rust, Lean or Hax code. Only the Copier layout was tried.
- Every time and size for the Rust backend. The limits above are targets, not measurements.
- Whether Hax 0.5.1 works as described here. The documentation I read covers up to 0.4.2.
- Whether garde's rules and utoipa's API description stay in step. If they do not, `api-fuzz` should catch it.
