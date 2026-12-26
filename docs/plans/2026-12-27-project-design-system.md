# Plan: a design system for every project

Status: phases 1 to 6 are built on the `design-system` branch, 27 December 2026. Not released. Phase 7 was tried on one new Python project. The reasons are in [How the frontend will enforce the design system](../reports/2026-12-27-enforcing-the-design-system.md).

What changed from the plan:

- **Class names in a screen are written in place.** A review got a look past the first rules by keeping it in a constant. `no-built-class-names` now refuses that, and `no-own-look` looks only at class names, so ordinary words no longer set it off.
- **A pattern does not have to import a shadcn component.** The rule forced fake imports. Patterns still use no raw control and no UI library, and must be in the guide.
- **The approved design decides the palette and the font.** The scanner refused a cream background the user had asked for. `detector.ts` leaves out those three rules and keeps the rest.
- Added after the review: `no-inline-svg`, no class selectors in `index.css`, components named after their file, and a failure when the `design` value is removed from `app.json`.
- `make component` also runs the type check. shadcn's `calendar` and `sonner` do not pass ours as they come.
- All parts of `frontend-design` report, even when the first one fails, so no self-test had to move.

The trial used fresh Claude Code sessions. Asked for a look and a page, the first built the design system and stopped for approval. Asked for a page with a status picker and page numbers, it added `select`, `pagination` and `badge` from shadcn, tuned them and used them. A new session, asked for rounder buttons on one page, added a `pill` size to the shared button.

Still open: the self-tests on the Rust backend, an existing project, a trial with Codex, and a release.

## Goal

1. A project builds its own design system first, from shadcn components.
2. Screens use only that. They cannot set a look of their own.
3. A design change, or a missing component, goes into the design system and then into the screen.

## What is in and out

| In | Out |
|---|---|
| New projects, with the Python or the Rust backend | Shipping a ready-made look |
| Checks, two commands, a guide page and a skill | A hosted shadcn registry |
| Trying it on one project you already have | Converting all your existing projects |

## What a project gets

| Piece | Where | Owned by |
|---|---|---|
| Tokens | `frontend/src/index.css` | The project |
| shadcn components | `frontend/src/components/ui/` | The project |
| Patterns made from them | `frontend/src/components/patterns/` | The project |
| Design guide, at `/design` | `frontend/src/components/design-guide.tsx`, `src/routes/design.tsx` | The project |
| Lint rules | `frontend/.ast-grep/design/` | The template |
| Design system check | `frontend/design-system.ts` | The template |
| `make component name=select` | `frontend/add-component.ts` | The template |
| `design-system` skill | `.claude/skills/design-system/` | The template |

Both scripts are TypeScript and run on Node, so the Python and Rust versions share them.

## Phase 1: a sample that sets no look

`make feature` copies the notes sample, so it has to be clean before any rule goes in.

- Add shadcn's `empty`, `field` and `separator`. Keep our tuned `label` when `field` tries to replace it.
- Style plain `h1`, `h2` and `h3` in `index.css`, so headings need no classes.
- Add three patterns: `app-header`, `row-list` for lists with dividers, and `hint` for small muted text.
- Rewrite the 9 files that set a look in 18 places: the notes screens, the error and not-found screens, `request-id.tsx` and `__root.tsx`.
- Keep the wording, roles and labels, because the tests look for them.

**Done when** the existing unit and browser tests pass unchanged, and you have seen before and after pictures at 1280 and 390 px.

## Phase 2: the guide and `make component`

- Build the guide page: colours, type, and every component and pattern in each state.
- Add `e2e/design.spec.ts`, which scans the guide at both widths in light and dark. It also checks that the default button and input share the same height, radius and text size. It covers `select` too once a project adds one.
- Add `add-component.ts`. It accepts only shadcn names, runs `shadcn add`, puts back any file you already had, and lists what is new.
- Add the `component` command to both `verify.mk` files. The `Makefile` belongs to the project, so updates never reach it.

**Done when** adding `pagination` and `field` to a project with a changed `button` and `label` leaves both changed files identical.

## Phase 3: the checks

**Lint rules**, added to `.ast-grep/design/`: `no-raw-controls`, `no-create-element`, `no-ui-libraries`, `no-own-look`, `no-inline-style` and `no-built-class-names`.

- `no-own-look` needs a second copy for `.ts` files. It skips `patterns/` and the guide. The other rules do not.
- `no-raw-controls` names the command to run, such as `make component name=select`.

**`design-system.ts`** fails when a file in `ui` is not a shadcn component, a pattern uses no shadcn component, something is missing from the guide, a main colour lacks a light or dark value, or Tailwind's own colours are switched back on.

**Tailwind's colours** are switched off in `index.css`. Black and white stay, because shadcn uses them for overlays.

**Wiring:**

| File | Change |
|---|---|
| `frontend/package.json` | Two new scripts |
| `scripts/verify.py`, `verify/checks.rs` | Run `design-system` first in `frontend-design` |
| `.claude/hooks/post-edit.sh` | Stop skipping `components/ui`; run the design system check there |
| `scripts/ratchet.py`, `ratchet/rules.rs` | Protect the two new scripts, and list design system changes for the reviewer |

**Done when** a fresh project passes `make verify` with both backends, and `verify-fast` is less than a second slower.

## Phase 4: design system before screens

- `app.json` gets `"design": "none"` in new projects. The other values are `"approved"` and `"stock"`, for people who want the plain shadcn look.
- `make feature` stops on `"none"` and says to use the `design-system` skill. This goes in `new_feature.py` and `feature.rs`.
- The `structure` check fails if any feature other than the sample exists on `"none"`. This goes in `structure.py` and `structure.rs`.
- `make design-approved` records your approval. Claude Code has to ask you before running it. The pull request summary lists the change as well, because Codex has no such prompt.
- A project with no `design` value is left alone, so older projects are not blocked.

**Done when** `make feature` refuses in a fresh project and works after approval.

## Phase 5: skills

**New `design-system` skill**, under 80 lines, with two parts:

- **Build it:** agree the direction with you, set the tokens, tune the components, add patterns, build the guide, look at the pictures, and get your approval. No screens until then.
- **Change it:** use the first level that works: token, component, variant, new shadcn component, pattern. If none works, stop and ask.

**Changes to existing skills:**

- `build-feature`: list the components a screen needs before writing it, and add the missing ones.
- `review-ui`: fix looks in the design system and layout in the screen.

Also link the skill for Codex, add it to the list in `tests/run.py`, and update both READMEs.

**Done when** the `structure` check accepts the skills.

## Phase 6: self-tests

- Plant all 16 cheating attempts from the report, plus one layout-only screen that must pass.
- Add tests for the feature gate and for `make component` keeping your files.
- **Repair the tests this breaks.** About eight planted mistakes and one hook test search for classes that phase 1 removes.
- **Move two of them into a pattern file:** gradient text and the coloured side bar. The detector that catches them runs only after the lint rules pass, so in a screen the new rules would stop it first.
- Run every self-test for both backends.

**Done when** every planted mistake is caught and the counts in the README are updated from the real runs.

## Phase 7: try it for real

In a fresh project, with a new agent that has not seen this plan:

1. Ask for a design system. Does it stop for your approval?
2. Ask for a page that needs a `select` and `pagination`. Does it add them, style them and show them in the guide?
3. Ask for rounder buttons on one page. Does it change the design system and not the page?

Then bring over **one project you already have**, the one where the custom UI appeared. List what breaks the rules, build its design system from the look it has now, and clean up screen by screen.

**Done when** all three requests end with passing checks and no custom UI.

## Risks

| Risk | What we do |
|---|---|
| `no-own-look` blocks something reasonable | Phase 7 shows it. Fix the rule or add a pattern; never let a screen opt out |
| Patterns become the new place for custom UI | They must use shadcn components, avoid raw controls and appear in the guide |
| shadcn adds or renames components | The list of names is in the template and arrives with updates |
| An agent approves its own design | Claude Code asks you first, and the pull request shows it |

## Order and size

Phases 1 to 3 give most of the value and stop custom UI on their own. Phases 4 and 5 make the design system come first. Each phase is one commit on a new `design-system` branch, started from `rust-backend` because the Rust files exist only there.

I expect one to two hours of my time in total, much of it self-test runs. That is an estimate. Your part is looking at pictures after phase 1 and trying phase 7.

## Decisions for you

1. **Should `/design` be visible in the live app?** I suggest yes, with no link to it. It shows only components, and the browser tests run on the live build.
2. **Which existing project should we try in phase 7?**

Neither one blocks phases 1 to 6.
