---
name: review-ui
description: Look at the rendered interface and fix what no check can see. Use after building or changing a screen, and when the user says the UI looks generic, plain, cluttered, off, or like AI made it.
---

# Review the interface

The checks already cover colours, one-off sizes, nested cards, contrast and overflow. Do not go over those again. This is for what needs eyes.

## 1. Look

Run `make check name=browser-tests,design-guide`. Every design scan saves a picture at `frontend/test-results/pages/<test>/screen-<width>.png`. Open each one for the screen you are reviewing.

You need to see it with data, empty, on an error, and at 390 pixels wide. If a state has no picture, add a test that reaches it and calls `expectCleanDesign(page)`. Do not review from the code.

Open the design guide's pictures too, in `frontend/test-results/guide/`, and compare. The screen should look like the same product: the same components, used as the guide shows them.

If `design/<plural>/` has pictures the user approved, open each one beside the new picture of the same state and width. List every difference in order, grouping, spacing, wording and colour, apart from the data itself. If the feature is new, put back what changed, or ask the user about it. If the user has asked for a different look or layout since then, the pictures are out of date: do not undo the change. To replace them, feed the screen from a `sample.ts` again, as the `build-feature` skill says, ask the user to approve it, run `make screen-approved name=<plural>`, and go back to the real data. If a `brief.md` is there, check that the screen shows what it lists and leaves out what it leaves out.

## 2. Ask

1. What did the user come here to do? Is that the first thing you notice?
2. Cover the title. Could this be any other product? If so, show more of what is particular to this one: its real fields, units, dates and states.
3. What is in a box that spacing, a heading or a line could separate?
4. Are related things close together, with clearly more space between groups?
5. Is there one main button? Do the others look secondary?
6. Does the empty state say what to do next? Does the error say what happened and offer a way on?
7. Does each button name its action, such as "Send invoice" and not "Submit"?
8. Does it hold up with a very long name, a hundred rows and a missing value?
9. For each hand-built piece, is there a shadcn component it replaces? Tabs instead of toggled buttons, a table instead of a grid of divs.

## 3. Fix

Change the fewest things that answer the questions you failed. Keep the look the project already has, unless the user asked for a new one.

- **How something looks**, such as a colour, a corner, a shadow or a size of text: fix it in the design system with the `design-system` skill. Every screen gets the fix.
- **How things are arranged**: order, grouping, spacing, width and wording. Fix it in the screen.

Adding a gradient, an icon, an animation or a badge is not a fix for a plain screen. Better order, spacing and wording is.

Run the browser tests again and look at the new pictures once.

## 4. Stop it coming back

If you fixed the same thing on an earlier screen, use the `add-check` skill.

## Reply with

The differences from the approved pictures, the questions that failed, what you changed for each, and the paths of the pictures.
