---
name: product-ux
description: Decides what a screen or flow should do before it is designed or built, and finds why an existing one is hard to use. Use for a new page, dashboard, feature or flow, for a redesign, and when the user says a screen is confusing, crowded or not useful. Not for small visual changes.
---

# Product and UX

Decide what the person needs before deciding how it looks.

## 1. Find the job

Read the request, the code and the real data first. Then ask only what you
could not find, three questions at most:

- Who opens this, and what is happening around them at that moment?
- What must they decide or do before they leave?
- What do they do today without it?

Mark anything you assumed as an assumption.

## 2. Write the brief and show it

1. **The sentence.** "[Person] opens this when [moment], to [decide or do one thing]."
2. **Must see.** At most three things, in the order they need them.
3. **Leave out.** What the data offers but the job does not need, and why.
4. **Steps.** From opening to done. Count clicks and fields. Remove any step
   that is not needed to get the same result safely.
5. **What can go wrong.** Empty, loading, failed, out of date, very long, no access.
6. **Consequences.** Easy to undo: do it at once and offer undo. Hard to undo,
   or seen by others: ask first, and name the thing and the effect.
7. **Words.** One name for each thing, in the user's language.

8. **Tests.** One name for each thing the person must be able to do, and one for
   what must be refused.

Save it as `design/<plural>/brief.md`, with the name `make feature` will use,
such as `design/refunds/brief.md`. Show it, and stop until the user approves.
If they say to skip the brief, skip it.

## 3. Test every block

For each block on the screen, ask: what would this person do differently
because of it? If nothing, remove it. If two blocks serve the same decision,
combine them. If a value goes out of date, show when it was checked or drop it.

## 4. Walk through it

With the screen built or drawn, act as that person with real data. At each step:

1. Will they know this is the right thing to do?
2. Will they notice the control?
3. Will they expect it to do what it does?
4. After using it, will they see that it worked?

Any "no" is a problem to fix. Then try once more after an interruption, an
error, and with the longest real data. If you can start a separate agent, give
it the person and the task, not your reasoning.

## Reply with

The brief, what you left out, and any step that failed the walk-through. Say
that a walk-through is not a test with real users.
