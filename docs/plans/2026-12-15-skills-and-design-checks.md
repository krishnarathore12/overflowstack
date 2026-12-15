# Plan: skills and design checks for overflowstack

Status: built on the `skills-and-design-checks` branch, 15 December 2026. Not released.

What changed from the plan:

- shadcn's hooks go to `src/components/ui/hooks`, with the rest of shadcn's code, so your own hooks stay under every rule.
- FastAPI's skill is linked from the root `.claude/skills`. Claude Code did not find it in `backend/.claude/skills`.
- Each design scan also saves a picture, which `review-ui` reads.
- Also fixed on the way: `lucide-react` was missing, the stock red failed contrast on its own delete button, and `verify-fast` could fail on code that had just been corrected.
- Each skill was tried on one request, not three.
- `src/components/ui` is not linted at all. It is shadcn's code: adding every component broke about 19 rules. Edits made there are not linted either.

Still open: tagging a release.

## Goal

1. Give agents skills for the work that needs judgment.
2. Make generated UI look less like AI slop, and enforce it the way the template enforces everything else.

The rule for deciding where something goes:

- A machine can decide it: make it a **check**.
- It needs judgment or several steps: make it a **skill**.
- Agents learn it by copying: fix the **sample**.

## What the research found

Everything here was run on a throwaway generated project, not read from documentation.

| Finding | Evidence |
|---|---|
| Impeccable has a command-line detector with real exit codes | `impeccable detect`, 62 rules by its own README, Apache-2.0, installs with pnpm |
| Scanning source files is fast but shallow | About 0.1 s. On a page of planted slop it reported 6 findings |
| Scanning the rendered page is much stronger | 18 findings on the same page, about 2 s with Playwright's browser |
| It can attach to the browser the tests already run | Took 1 to 2 s per scan and caught two planted problems in an error state |
| The current linter catches none of the planted slop | Adding oxlint's `jsx-a11y` plugin catches 3 accessibility problems and passes on today's code |
| Five small ast-grep rules cover most of what the source scan misses | All caught their planted cases, with no false alarms in the template's own code |
| The detector has a blind spot | 4.13.5 misses text coloured `oklch(0.371 0 none)`, which is how Tailwind writes its neutral greys |
| The sample UI passes the detector and still looks generic | See phase 2 |
| **The no-comments check can be switched off today** | `// ast-grep-ignore` plus a blank line at the top of a file hides every comment in it. Both `no-comments-typescript` and `ratchet` still pass |

## What we take from impeccable

Take the detector and the ideas. Do not bundle the plugin: it adds its own SessionStart, PostToolUse and Stop hooks next to ours, its hook never blocks, and it brings 24 commands for a job we need a small part of.

Its audit scores five areas. This is where each one lands:

| Audit area | Where it goes here |
|---|---|
| Accessibility | `jsx-a11y` in oxlint, plus contrast and heading order in the rendered scan |
| Performance | Skipped for now. Nothing in the sample needs it |
| Theming | Lint rule: colours come from the tokens in `index.css` |
| Responsive | Rendered scan at phone width, for overflow |
| Implementation integrity (slop) | Detector, five lint rules, and the `review-ui` skill |

Its `craft-floor.md` list of things to refuse is the best source for `review-ui`. We write our own wording and credit it in the README.

## Phases

Each phase is one pull request and leaves the template passing.

### Phase 1: close the suppression holes

New rules are pointless if they can be silenced unnoticed, so this comes first.

- `scripts/ratchet.py`: count `ast-grep-ignore`, `impeccable-disable` and `data-impeccable-ignore` as suppressions.
- `scripts/ratchet.py`: add `frontend/.ast-grep/*` and `.impeccable/*` to `CHECKER_CONFIG`. The existing `frontend/rules/*` entry points to a folder that does not exist.
- `.claude/settings.json`: deny commands that set `RATCHET_OVERRIDE`. Today an agent could set it itself.
- `tests/run.py`: one canary for each suppression.

**Done when** the file-level `ast-grep-ignore` trick fails `make verify-fast`.

### Phase 2: fix the sample UI

`make feature` copies the notes sample into every feature, so its look spreads. This is probably the biggest win against slop.

| Now | Change to |
|---|---|
| Bordered rows inside a bordered card | One surface, rows split by dividers |
| Page title is 16 px, the same weight as a card title | A real page heading, clearly larger than body text |
| "Loading notes…" as plain text | Skeleton rows in the shape of the list |
| "No notes yet." and nothing else | The same line, plus what to do next |
| "Could not load notes." with no way forward | The same line, plus a retry button |
| A card floating on an empty page | A simple app shell: header with the app name, then content |

Keep the existing wording where tests and canaries match on it. Projects already generated own their `src/`, so they will not receive this.

**Done when** screenshots at 1280 and 390 px, with data, empty, loading and error states, have been looked at and approved by you.

### Phase 3: quick design check (`frontend-design`)

Runs in `verify-fast` and after each edit.

- Add `impeccable` as a dev dependency with an **exact** version. It released 4.13.0 to 4.13.17 in two weeks, so a range would change the rules under us. The 7-day age rule currently allows 4.13.5.
- Run it with `--no-config`, because a project config file can switch rules off.
- Add `jsx-a11y` to `.oxlintrc.base.json`.
- Add these ast-grep rules, skipping `src/components/ui`:

| Rule | Stops | Message says |
|---|---|---|
| `no-raw-colors` | `text-gray-400`, `bg-white`, `text-[#f0a]` | Use a token such as `text-muted-foreground` |
| `no-arbitrary-sizes` | `text-[9px]`, `mt-[13px]` | Use the spacing and type scale |
| `no-nested-cards` | A `Card` inside a `Card` | Use spacing or a divider |
| `no-kicker` | Small uppercase label above a heading | Delete it; the heading is enough |
| `no-emoji-icons` | Emoji used as icons | Use a lucide icon |

- Keep these rules in their own ast-grep config and package script. The edit hook labels everything from the current config as "Comments", which would mislead the agent.
- Add one canary per rule, plus one each for gradient text, a side-tab border and a clickable `div`.

**Done when** a fresh project passes, every canary is caught, and `verify-fast` is at most about a second slower.

### Phase 4: rendered design check

Runs inside `browser-tests`, so only in `make verify`.

- `scripts/e2e.py` picks one more free port, and `playwright.config.ts` opens the browser's debugging port on it.
- A template-owned helper, `expectCleanDesign(page)`, runs `impeccable detect --cdp` against the page as it stands and fails with the findings.
- `e2e/notes.spec.ts` calls it with data, when empty, on error, and once at 390 px. `make feature` copies that file, so new features get it for free.
- `scripts/structure.py` requires each feature's browser test to call it.
- Do not use `chromium.executablePath()`. It points to the full browser, and setup installs only the headless shell. Attaching to the running browser avoids the problem.
- Leave dark mode out until the template has a way to turn it on.

**Done when** a low-contrast error message fails `browser-tests`, and the added time is about 5 s or less.

### Phase 5: the skills

Three skills in `template/.claude/skills/`, each one short file. They call `make` targets and do not repeat rules that a check already enforces.

**`add-check`**: turn a correction into a check.
1. State the mistake in one sentence and find a real example.
2. Pick the first level that works: remove the possibility, then a type, then an existing lint rule, then ast-grep, then a test, then a script in `verify.project.json`.
3. Write the failure message so that it names the fix.
4. Plant the mistake, see the check fail, undo it, see it pass. Show both outputs.
5. If no level works, say so and stop. Do not write it down as prose.

Based on the `correct` skill in pstack (MIT), which the README already credits. Differences: it ends in this template's own files, and it never falls back to documentation.

**`build-feature`**: go from a request to a working feature.
1. Write the acceptance test names first, from the request.
2. Run `make feature`, then replace the sample's fields, limits and indexes with the real ones.
3. Follow the order model, migration, API types, screen, tests. Read the generated migration before applying it.
4. Cover what the sample lacks: edit, delete, paging, and links between features that cannot import each other.
5. Design all four states, then run `review-ui`.

**`review-ui`**: look at the result, for what no detector sees.
1. Take screenshots at 1280 and 390 px in each state, and open them.
2. Answer: what is the main task here, and is it the most obvious thing? Could this screen belong to any other product? Is anything boxed that spacing could separate? Does each empty and error state say what to do next? Do buttons name their action?
3. Fix, then look again once.
4. If the same problem shows up twice, use `add-check`.

Supporting changes:

- `scripts/structure.py` checks skills like code: the name matches the folder, there is a description, the file is under 80 lines, and every `make` target it mentions exists.
- `scripts/setup.sh` links FastAPI's own skill, which ships inside the installed package, into `backend/.claude/skills/`. The link is ignored by git, so it always matches the installed version. One `ln` is enough; the `library-skills` tool is still 0.0.x.

**Done when** each skill has been run in a real Claude Code session on three tasks, and the results are written down. The README says the hooks have never run in a real session either, so this covers both.

### Phase 6: dropped columns and tables

- `scripts/ratchet.py`: fail when a new migration's `upgrade()` calls `drop_column` or `drop_table`. A prototype catches this and ignores the normal `downgrade()`.
- A human accepts it with the existing `ratchet-override` label.
- Known cost: the label accepts every finding in that pull request, not only this one.

### Phase 7: shadcn hooks, docs and release

- `components.json`: point `hooks` to `@/lib/hooks`. Today `shadcn add use-mobile` creates `src/hooks`, which the layout check rejects.
- That alone is not enough: the same file then fails lint on `set-state-in-effect`. Decide between rewriting the hook and exempting shadcn's hooks.
- Update the check counts in `README.md` and `site/src/data/site.ts`. The site already says "Thirteen quick checks" where the README says 14.
- README: a short list of optional personal skills, and credit for impeccable.
- Tag a release. `copier update` needs tags, and the repository has none.

## Not bundled

| Skill | Why | Instead |
|---|---|---|
| shadcn | Looks for its config in the project root, where it finds none, and downloads the latest CLI each time it loads | Personal install. Its colour rule becomes a check |
| Supabase Postgres | Useful, but not specific to this template | Personal install |
| Impeccable plugin | Overlapping hooks and many commands | Personal install for redesigns; the detector is built in |
| Vercel React, py-pit, react-query | Conflict with the layout, or barely maintained | Skip |

## Decisions needed

1. **Strictness.** Recommended: the new rules fail from day one. There are no tagged releases, so no project is expecting gentle updates.
2. **Sample look.** Recommended: stay neutral and fix structure only. A strong visual identity in the template would become the next sameness.
3. **shadcn hooks.** Recommended: exempt them from that one lint rule, as `src/components/ui` already is for others.

## Not tested

- The detector on Linux, which CI uses. A Linux package exists.
- The full `make verify` with these changes. The prototype ran the quick checks only, with a stand-in for the API.
- The three skills. They do not exist yet.
- Whether Claude Code picks up the linked FastAPI skill from `backend/.claude/skills/`.
