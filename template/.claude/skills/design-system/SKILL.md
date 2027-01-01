---
name: design-system
description: Build the project's design system, or change how anything looks through it. Use when the user wants a look, a theme, a brand or a design system, asks to change how things look ("make the buttons rounder", "change the colours"), when `make feature` refuses because there is no design system, and when a screen needs a component the project does not have yet.
---

# The design system

Screens only arrange things. How anything looks lives in three layers:

| Layer | Where |
|---|---|
| Tokens: colours, type, radius, depth, motion, row height, and styles for plain elements such as `h1` | `frontend/src/index.css` |
| shadcn components, tuned to this project | `frontend/src/components/ui/` |
| Patterns: pieces the product repeats, such as `PageHeader` and `Hint` | `frontend/src/components/patterns/` |

The guide, `frontend/src/components/design-guide.tsx`, shows every component and pattern at `/design`. `index.css` styles no class of its own but `.dark`, and a file in `ui` exports only the parts of its component, named after the file. `"design"` in `app.json` says whether the user has approved the system. Text has no class names of its own, because `cn` drops names it does not know. Titles use `h1`, `h2` and `h3`, sentences and rows `p` and `Row`, names of fields `FieldLabel`, small grey text `Hint`, and a total with its name `Stat`.

## Depth

Four levels, each with one shade and one shadow. Use them for every new component and pattern:

| Level | For | Classes |
|---|---|---|
| Sunk in | inputs, selects, text areas | `bg-field inset-shadow-xs` |
| Page | the page itself | `bg-background` |
| Raised | cards, lists, tables; outline buttons use `shadow-xs` | `bg-card shadow-sm ring-1 ring-foreground/10` |
| Floating | menus, popovers, dialogs | `bg-popover shadow-lg ring-1 ring-foreground/10` |

`shadow-main` is for the main button only. Rows and text stay flat. In the dark a shadow hardly shows, so a higher level is lighter: keep `background`, `card` and `popover` apart in every palette.

## Motion and rows

Motion shows what changed. It is short, never decoration, and never for what the keyboard starts or what people see many times a day. Use `duration-(--motion-quick)` for hover, press and what leaves, `duration-(--motion-menu)` for menus, tooltips and fades, and `duration-(--motion-panel)` for dialogs, side panels and anything that changes place or size, with `ease-(--ease-enter)` for what appears and `ease-(--ease-move)` for what moves. Name what changes, not `transition-all`. When less motion is asked for, `--motion-panel` is 0 and shadcn's slides and zooms stop, so only colours and fades are left. While a button saves, give it `busy`, not `disabled`; on a form that stays on the page, `done` shows a tick until something changes. While a list loads, show `RowListLoading` with as many rows as a usual answer. Checks refuse the rest and name it. `make looks` also offers motion. **Calm**, where every project starts, moves things in 250 ms and sinks a pressed button 1 px. **Lively** takes 400 ms with a small spring and shrinks a pressed button to 97%. **Still** adds `, all` to the `@media (prefers-reduced-motion: reduce)` line in `index.css`, so everyone gets what those who ask for less motion get; a later pick takes it off. Those who ask always get Still. Rows are **Normal**, 12 px above and below, or **Compact**, 6 px, through `--row-space`, which `Row` uses, and so do table cells that `make component` adds. Buttons keep their height. Put a list that scrolls inside a card, a dialog or a side panel in `ScrollBox`, with a `label` and a height such as `max-h-96`: its edges fade where there is more. When a project waits for AI, add a `Thinking` pattern made from shadcn's `shimmer` class, which is already imported and stops for those who ask for less motion.

## Icons

Icons come from `frontend/src/components/icons.tsx`, which passes on the ones the app uses. Export a new one there. To change the icon set, change that file only, and keep its names. Give one to an action, a search field, a status, an error or an empty state, so it is recognised faster. Put it before the text, as `<Plus data-icon="inline-start" />`, and put a search icon in an `InputGroup`. A button with only an icon needs an `aria-label`. Use the same icon for the same action everywhere. Leave icons out where they would repeat, such as the same one on every row, and out of headings.

## Build it

Do this when `app.json` has `"design": "none"`, or `"stock"` and the user now wants a whole look of their own. Write no screen until the user approves.

1. **Agree the direction.** Ask what the product is and who uses it, for a brand, or for a site or app whose look they like. Also ask whether they have a logo, as a file. Ask three questions at most. Follow the `design-taste` skill when choosing what to offer. If they want the starting look, ask them to confirm, then still do step 4, if they have a logo, and steps 6 and 7: even the stock select must match the button's text size on a phone, which the check of the guide measures. Then run `make design-approved stock=1` and stop.
2. **Choose in the running app.** Never offer only names or colour codes in chat. Write three palettes that suit the product to `frontend/.looks/palettes.json`, as `{"Cobalt": {"light": {"background": "oklch(1 0 0)"}, "dark": {}}}`, each with every colour that `index.css` has in `:root` and `.dark`. Leave out the sidebar and chart colours unless the product needs its own: they are filled in from the main ones. `success` and `warning` mean good and needs attention, so keep them green and amber. Choose three to five variable fonts from fontsource.org. Then run `make looks fonts="geist mona-sans host-grotesk" chars="₹"`, with the characters the product needs beyond English. It refuses text that is hard to read, a missing colour, and a font that lacks a character or whose numbers do not line up. Fix what it names. For a script such as Hindi, join a second font: `geist+noto-sans-devanagari`. Start `make dev`, or `make dev-web` without a database, and ask the user to try the bar at the bottom on `/design` and on a real page: press a button, and move the panel under "Motion". Recommend one mix, with Calm unless the product is playful. When they say they like what they see, even as "I like the blue one", run `make looks pick=shown`. It writes the colours, font, corners, motion and row height on their screen to `index.css`, prints them, and removes the bar. Tell them what it printed. If they name another mix, run `make looks pick="Cobalt, Mona Sans, Square, Calm, Normal"`. If they keep the look they had, run `make looks pick=none`. The shade of fields and the shadows are mixed from the palette, so they follow it: check them under Depth in the guide.
3. **Components.** If you know what the first screens need, add the missing components now, as in "Add a missing component" below. Tune each file in `components/ui` so they agree with each other: heights, radius, padding, shadow, and the hover, focus, disabled and invalid states.
4. **Logo.** If they have one, make a `Logo` pattern in `patterns/logo.tsx` from their file, unchanged, with the product's name as its text or label. Show it in `AppHeader` in place of the plain name, and in the guide. Put its mark in `frontend/public/favicon.svg` for the browser tab; for a PNG, also change the icon line in `frontend/index.html`. Check that it can be seen in light, in dark and at 16 pixels. If they have none, keep the name as text and say that the tab still shows the template's icon. Never draw or invent a logo unless they ask for one.
5. **Patterns.** Add one now only for something the product will repeat on several screens, such as a description list or a danger zone. It may use components from `ui` or plain elements with token classes, but no raw control such as `<button>` and no UI library. A screen that combines components without a look of its own needs no pattern.
6. **Guide.** Show every component and pattern on `/design`: each variant, each size, and the disabled and invalid states. Show each pattern a second time in `<InCard>`, or in `<PageWide>` if it is as wide as the page. Show a dialog, menu, popover or select by its trigger. A check clicks each trigger on a desktop in light and on a phone in dark, scans what opens, and saves it as `open-<number>-<width>.png`.
7. **Look.** Run `make check name=design-guide`. Open its pictures in `frontend/test-results/guide/`, light and dark, wide and narrow. Fix what looks wrong and look again. Do not judge it from the code.
8. **Ask for approval.** Show the user the pictures, and say they can open `/design` after `make dev`. Wait until they say yes. Then run `make design-approved`. Never run it on your own judgment.

## Change it

Change the system, not the screen. Use the first level that does what was asked, and no more:

| Level | For example |
|---|---|
| A token in `index.css` | "warmer colours", "rounder corners everywhere" |
| A shared component in `ui` | "rounder buttons" |
| A new variant of that component | "a quieter button for the toolbar" |
| A shadcn component the project lacks | a select or pagination: see below |
| A pattern in `patterns` | a plan picker made from cards and a radio group, whose chosen card is outlined; a danger zone |

If none works, as for a map or a signature box, stop and ask the user.

When the user asks for a look on one screen, it still goes in the system. Before changing a component, search `frontend/src` for its imports, name the other screens that use it, and ask whether they should change too. Wait for the answer. If they should, change the component. If not, add a variant in the same file and use it on this screen alone. A token reaches every screen, so say so.

Then update the guide, run `make check name=browser-tests,design-guide`, and look at the pictures of the guide and of each screen that changed.

## Add a missing component

1. **Get it.** If shadcn has it, run `make component name="radio-group pagination"`, with shadcn's names. It keeps the files you already have, lists what it added, and runs the type check. If it says the types fail, tune the new file as it says, or update the package it names, until `make check name=frontend-types` passes. If shadcn has no such component but it can be made from shadcn components and needs a look of its own, make it a pattern in `patterns`, after adding the components it is made of. Icons come from `@/components/icons`, and a chart from `make component name=chart`. Otherwise stop and ask the user.
2. **Match its neighbours.** It has already given the new files our focus outline and speeds, and it prints what it changed. Tune every file it added, including those that came along with the ones you asked for. Colours, fonts and radius come from the tokens by themselves. Height, padding, shadow, and the hover, focus, disabled and invalid states do not: copy them from the nearest component you have tuned. A select matches the input; pagination's links match the button.
3. **Show it.** Add it to the guide, in each of its states, next to the components it resembles.
4. **Look.** Run `make check name=design-guide` and open its pictures. The new component must look as if it was always there.
5. **Use it** in the screen.

## Reply with

The level you used for each change and why the ones above it did not work, the other screens it changes, and the paths of the pictures. When building the system, end by asking the user to approve it.
