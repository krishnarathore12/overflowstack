# How the frontend will enforce the design system

27 December 2026

> **Built since.** This is the proposal. [The plan](../plans/2026-12-27-project-design-system.md) lists what changed when it was built.

**The goal.** Each project builds its own design system first, from shadcn components. Every screen then uses only that. When you change the design, the design system changes, and no custom UI appears.

**The answer.** An instruction to the agent is not enough, so checks enforce it. Screens lose the ability to set a look. The only place left to change the design is the design system.

I tried 16 ways to cheat a draft of these checks in a throwaway project. It caught all 16. **The template itself has not changed yet.**

## Why you got custom UI

Nothing stops it today. I built a screen from a hand-made button, dropdown, switch and card, and seven of the current checks passed it. An agent asked to change a design takes the shortest path, which is new markup in the screen it is editing.

## Three layers, each with its own limits

| Layer | Where | May do | May not do |
|---|---|---|---|
| **Tokens** | `src/index.css` | Set colours, type, radius, spacing, shadow | |
| **Components** | `src/components/ui` | Hold shadcn components, tuned to your design | Hold a component shadcn does not have |
| **Patterns** | `src/components/patterns` | Combine shadcn components, such as a status badge or page header | Use raw `<button>` or `<input>`, or import Radix |
| **Screens** | `src/features`, `src/routes` | Arrange components: flex, grid, gap, padding, width | Set any colour, font, border, radius or shadow |

The first three are the design system. Screens are its users.

## The checks

### 1. Lint rules on the code

These are ast-grep rules, the tool the template already uses for design checks.

| Rule | Stops |
|---|---|
| `no-raw-controls` | `<button>`, `<input>`, `<select>`, `<table>`, `<dialog>` and similar |
| `no-create-element` | The same controls made with `createElement` |
| `no-ui-libraries` | Importing Radix, `class-variance-authority`, MUI and others outside `ui` |
| `no-own-look` | Classes for colour, type, border, radius or shadow in a screen, even on a shared component |
| `no-inline-style` | `style={...}` and `<style>` |
| `no-built-class-names` | Class names glued together from pieces, which hides them from the other rules |

The failure message tells the agent where to go. For example:

> This sets a look outside the design system. Use a component or variant from @/components/ui. If none fits, change the design system, not this screen.

### 2. A script that checks the design system itself

`frontend/design-system.ts` fails when:

- a file in `ui` is not a shadcn component
- a pattern is not made from shadcn components
- a component or pattern is missing from the design guide
- a main colour has no light or no dark value

**The design guide** is a page at `/design` that shows every component in every state. Because a missing component fails the check, the guide cannot fall behind. The browser tests would also scan it for contrast and overflow.

### 3. Tailwind's own colours switched off

One line in the theme removes Tailwind's built-in palette. After that, `bg-pink-500` produces no CSS at all, while `bg-primary` still works. I confirmed both in a real build.

### 4. Design system before screens

- `make feature` would refuse to create a new feature until the project has a design system you approved.
- A check would also fail if a feature was added by hand before that.
- If you want the plain shadcn look, you can say so once and carry on.

I have not built or tested this part.

## When the checks run

| When | What happens |
|---|---|
| After each edit | The agent sees the failure at once and fixes it |
| End of the agent's turn | A failure sends it back to work |
| Commit, push and pull request | The same checks run again |

They are fast. The lint rules take about 0.02 seconds on the sample.

## What a design change looks like

You say: *"make the buttons rounder on the invoices page."*

1. The agent adds `rounded-full` to a button on that page. The check fails.
2. It opens `components/ui/button.tsx` and changes the shared button, or adds a variant.
3. Every screen and the design guide pick up the change.

A new skill, `design-system`, covers the judgment: agree the direction with you, set the tokens, tune the components, build the guide, and show you pictures before any screen is built. It also says which layer a change belongs in. The checks work even if the agent ignores the skill.

## When a page needs a component you do not have

Say you ask: *"add a billing page where I can pick a plan and page through invoices."* The project has no `select` and no `pagination`.

**1. List what the page needs.** Before writing the page, the agent compares its needs with `components/ui` and `components/patterns`. The `build-feature` skill makes this a step. If the agent skips it and writes a raw `<select>`, the check fails and names the command to run.

**2. Get the missing ones from shadcn.**

```bash
make component name="select pagination"
```

This runs shadcn's own command, with one protection. shadcn components depend on each other, so adding `pagination` also tries to replace your `button.tsx` with the stock one. The command puts your version back.

**3. Style them to your design system.** Part of this is automatic, and part is the agent's work:

| | How it gets your style |
|---|---|
| Colours, fonts, corner radius | Mostly automatic. shadcn components read your tokens |
| Height, padding, shadow, hover and focus | The agent edits the new file to match its neighbours. A select should match your input |

**4. Add them to the design guide.** The check fails until each new component is on the `/design` page. The agent then looks at a picture of the guide, with the new component beside the old ones.

**5. Build the page** from the components. The page still cannot set any look of its own.

If shadcn does not have what the page needs:

| Situation | What the agent does |
|---|---|
| It can be made from shadcn components, such as a plan picker from cards and radio buttons | Makes a pattern in `components/patterns` and adds it to the guide |
| It cannot, such as a map or a signature box | Stops and asks you |

**What I tested.** In a throwaway project I changed the shape of `button` and the weight of `label`, then added `pagination`, `field` and `select`. shadcn tried to replace both changed files, and both came back exactly as I had them. Four new files arrived, because `field` also needs `separator`. The design check then failed until they were in the guide. The types passed.

**What a check cannot fully judge** is whether the new component is styled well. I would add one test for the measurable part: on the guide page, the button, input and select must share the same height, radius and text size. I have not built that test yet. The rest needs the picture.

## Test results

| Attempt | Caught by |
|---|---|
| Hand-made button in a screen | `no-raw-controls` |
| Hand-made button in shared components | `no-raw-controls` |
| Hand-made button in a pattern | `no-raw-controls` |
| Direct Radix import | `no-ui-libraries` |
| Own card made from a `div` | `no-own-look` |
| Shared `Button` restyled in a screen | `no-own-look` |
| Class inside `cn()` | `no-own-look` |
| Class in a template string | `no-own-look` |
| Class kept in a `.ts` file | `no-own-look` |
| Hover colour | `no-own-look` |
| Inline style | `no-inline-style` |
| `div` acting as a button | The current accessibility lint |
| `createElement('button')` | `no-create-element` |
| Class name built from pieces | `no-built-class-names` |
| New non-shadcn file in `ui` | `design-system.ts` |
| shadcn component missing from the guide | `design-system.ts` |

The first draft missed three of these, so I added rules for them. A screen with only layout classes passed, as it should.

## What it cannot enforce

- **Taste.** A screen can use the right components and still be badly arranged. The `review-ui` skill and your eye cover that.
- **A bad change to the design system.** An agent can still edit `button.tsx` poorly. The guide shows the result, and the pull request would list design system changes for you to read.
- **Every trick.** Someone determined can still get around text-based rules. They stop the shortcuts agents normally take.

## What has to change first

- **The sample screens.** They break `no-own-look` in 18 places across 9 files. `make feature` copies them, so they must be clean before the rules go in.
- **Projects you already have.** They will fail the new rules until their screens are cleaned up. I would report these as a list to work through, starting with the screens you change.

## Order of work

1. Add the few shadcn components our own sample screens need, such as `empty` and `field`, and rewrite those screens.
2. Add the rules, the script, the design guide and `make component`.
3. Add the `design-system` skill and the `make feature` gate.
4. Put all 16 attempts in the self-tests, for both the Python and Rust versions.
5. Try it for real: build a design system in a fresh project, make a screen, then ask for a design change.
