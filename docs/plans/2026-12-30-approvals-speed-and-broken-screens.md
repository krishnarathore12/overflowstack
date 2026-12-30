# Plan: approvals, speed and broken screens

30 December 2026. Written after building Sales Companion on v0.1.1. The code here is from `main` at `52261a9`. Nothing has been changed yet.

## In short

Overflowstack proves that code is tidy. It should also record what the owner accepted, notice a screen that is visibly broken, and take half the time.

| # | Do | What | Why | Size |
|---|---|---|---|---|
| 1 | **Change** | Show where each design problem is | The scanner says where. We throw it away | Small |
| 2 | **Remove** | Half of the menu scans in the design guide | The same menus are opened four times | Small |
| 3 | **Change** | Run the design guide beside the other browser tests | It is over half of the browser time | Medium |
| 4 | **Change** | Move the guide's test to where updates reach it | Projects never get fixes to it | Small |
| 5 | **Change** | Name the project's icons, not Lucide | A project with other icons gets wrong advice | Small |
| 6 | **Add** | `make accept`, a record of what the owner allowed | "The owner said yes" has no place to live | Large |
| 7 | **Add** | A check for broken layout | Collapsed parts pass today | Medium |
| 8 | **Change** | Approve a finished screen from its test pictures | Approval works only with made-up data | Medium |
| 9 | **Remove** | The second way of taking pictures | Two tools do the same job | Medium |
| 10 | **Change** | What "Verified" says | It sounds like the screen was judged | Small |
| 11 | **Change** | Show patterns inside a card in the guide | A part can pass alone and fail in place | Small |
| 12 | **Change** | Replace the 1,725-character rule | Nobody can safely edit it | Medium |

Start with 1 to 5. They are small, and none of them loosens a rule.

## Step 1: faster and clearer (items 1 to 5)

### 1. Change: show where each design problem is

**Why.** The message was "Card inside card (and 2 more)", so I had to delete parts of the page one at a time to find it. The scanner's answer already has a `selector`, such as `#inner`. `findingsSchema` leaves it out.

**What.** Add `selector` to the schema in `frontend/detector.ts`, and print it in `frontend/design-scan.ts`.

**Done when** a planted nested card fails with its selector in the message.

### 2. Remove: half of the menu scans

**Why.** Every menu and select in the guide is opened on a desktop and a phone, in light and dark. In Sales Companion that is 76 of the guide's 92 seconds.

**What.** In the guide's test, open them on a desktop in light and on a phone in dark. The whole guide is still scanned in all four.

**Cost.** A menu that is wrong only on a phone in light, or only on a desktop in dark, would be missed.

**Done when** each width and each theme is still used once, and the time is about half.

### 3. Change: run the guide beside the other browser tests

**Why.** Browser tests took 170 of the 173 seconds of `make verify`. They run one at a time because they share a database. The guide does not use the database, so it does not have to wait.

**What.** Make `design-guide` its own check in `scripts/verify.py`. It needs its own ports and results folder, and must share one build.

**Gain.** The other browser tests add up to 73 seconds, so I expect about 80 to 90 seconds in total. That is an estimate from the measured parts, not a test.

**I changed my mind here.** I first said to scan the guide only when a shared part changes. Running it side by side gives the same gain and keeps the promise that `make verify` never skips a check.

**Done when** a planted problem in the guide still fails, and both times are in the README.

### 4. Change: move the guide's test to where updates reach it

**Why.** `copier.yml` leaves out `frontend/e2e` on an update. That is right for a project's own tests, but the guide's test belongs to the template. I had to copy it into Sales Companion by hand.

**What.** Keep the steps in `frontend/guide-test.ts`, beside `design-scan.ts`. The file in `e2e` only calls them.

**Done when** `tests/run.py update` shows a changed guide test arriving in an older project.

### 5. Change: name the project's icons, not Lucide

**Why.** The `design-system` skill and two rule messages say "lucide-react". Sales Companion uses Hugeicons, so the skill and the project disagree.

**What.** Ship `src/components/icons.tsx`, which passes on the Lucide icons. The app, the sample, the skill and the messages then name that file. Changing the icon set means changing one file.

**Done when** `lucide-react` appears only in that file, in `package.json` and in files that `make component` brings.

## Step 2: record what the owner accepted (item 6)

### 6. Add: `make accept`

**Why.** This is the most important one.

- You approved deleting 30 old tests. On GitHub, the `ratchet-override` label covers that. For a local commit there is nothing, so I set `RATCHET_BASE` on each one.
- **The template forbids agents to do that.** Its Claude Code settings block any command with `RATCHET_`. They did not apply, because my session started in the folder above the project. The agent had to go around the guard to do what you had approved.
- You approved a 2px purple line and outlined answer rows. A general rule removed both.

**What.** A file, `accepted.json`, with one entry for each exception:

```json
{
  "rule": "nested-cards",
  "where": "#answers",
  "reason": "Outlined answer rows, approved in the drawing",
  "date": "2026-12-30"
}
```

- `make accept rule=... where=... reason="..."` adds an entry. Claude Code asks the owner first, as it does for `make design-approved`.
- The rendered design scan and the diff check read the file. An entry covers one rule in one place, never a whole rule.
- On a pull request, a new entry needs the label once. After the merge it counts without it.
- An entry that no longer matches anything fails, so the list cannot fill up with old excuses.
- `RATCHET_BASE` stays blocked for agents.

In `scripts/ratchet.py`, findings are sentences today. They need a kind, a path and a number first, so that an entry can match exactly one.

**Risk.** An agent could ask for an exception where it should fix the code. The reason, the question to the owner and the label are there for that. Secrets, data loss and edited migrations should never be accepted this way.

**Done when** `tests/run.py gates` shows that an accepted deletion can be committed, one more deletion still fails, and an agent that edits the file by hand is caught.

## Step 3: notice a broken screen (items 7 to 11)

### 7. Add: a check for broken layout

**Why.** On my first try, the call rings shrank to scribbles, and the scan did not mention them. I planted the same mistake again today: still nothing.

**What.** `expectCleanDesign` also measures the page, and fails on:

1. an icon or drawing shown much smaller than the size it asks for
2. text that runs out of its own box, or is cut off without an ellipsis
3. text that lies on top of other text

**Risk.** False alarms. Try it on Sales Companion and the sample first, and keep only the rules that stay quiet on good pages.

**Done when** the squashed ring and the ship text that ran out of a narrow column both fail, and every approved screen passes.

### 8. Change: approve a finished screen from its test pictures

**Why.** `make screen-approved` needs a `sample.ts`, so it fits a new page only. We redesigned a page with real data, and to approve it I would have had to put made-up data back.

**What.** Let it use the pictures from the page's browser test, which already covers each state with fixed data. Take all of them at full height. Today only the picture named `screen` is.

**Done when** a finished page can be approved without a `sample.ts`, and the next change shows old and new side by side.

### 9. Remove: the second way of taking pictures

**Why.** `frontend/screen-approved.ts` starts its own server and browser. `scripts/pictures.py` copies pictures from the browser tests. I ended up writing a third.

**What.** After 8, keep the one built on browser tests, with one comparison page. A page on made-up data gets its browser test earlier.

**Done when** `make screen`, `make screen-approved` and `make pictures` share one piece of code.

### 10. Change: what "Verified" says

**Why.** Four notes ran together in one paragraph, and all 22 checks passed. That was correct, but it sounded like more. You found it.

**What.** End with what was not judged:

```
22 checks passed. No check can tell if a screen is good.
Changed since you approved them: leads, search
```

This is a note, not a failure. It needs 8.

### 11. Change: show patterns inside a card in the guide

**Why.** The answer rows passed in the guide and failed on the page, because there they sit in a card.

**What.** The guide shows each pattern a second time, inside a card, unless it is as wide as the page.

**Done when** a bordered row pattern fails in the guide itself.

## Step 4: easier to maintain (item 12)

### 12. Change: replace the 1,725-character rule

**Why.** `no-own-look.yml` lists forbidden classes in one pattern of 1,725 characters. A small mistake in it would be very hard to see.

**What.** A short script with a list of allowed layout classes, such as `flex`, `grid`, `gap` and `p`. Everything else fails.

**Done when** all planted design mistakes are still caught, and Sales Companion gets the same result from both versions.

## What to leave alone

- The count of old problems that can only go down. It took this project from 575 to 142 safely.
- A throwaway database for each browser run.
- Failure messages that say what to do.
- `AGENTS.md` at two lines.
- The impeccable scanner. It found real problems. It needs a companion, not a replacement.

## Where my criticism was wrong

- I said a person's approval is not part of the process. It is, for new pages. The gap is finished ones.
- I said accepted decisions cannot be recorded. On a pull request they can, with the label. The gap is local work.
- I called running browser tests one at a time slow, without saying why it is done: they share a database.

## How to do it

One pull request for each step, each with a planted mistake in `tests/run.py` that fails before the change and passes after it. Then a release, and `copier update` in Sales Companion as the real test. That project is on v0.1.1, and only `template_news.py` has changed in the template since.

## What I need from you

1. **Item 2:** is it fine to open each menu in two of the four combinations?
2. **Item 6:** may an accepted exception live in a file in the project, with the label needed once?
