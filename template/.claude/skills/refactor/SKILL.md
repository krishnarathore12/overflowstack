---
name: refactor
description: Cleans up a feature that already works, without changing what it does. Use when the user says "refactor this", "clean this up", "bring this up to standard" or "reduce the debt", wants an old screen moved to the design system, or asks what to do about `baseline.json`. Not for new features or for fixing a bug.
---

# Refactor a feature

One feature at a time, in two pull requests: the first records what it does, the second changes the code. A redesign is a third.

If other work is not committed, stop and ask. Never commit or push unless the user has asked for it.

## 1. Choose

1. If there is no `baseline.json`, run `make verify-fast`. If it passes, there is no counted debt: ask what the user wants cleaned up. If it fails on old code, run `make baseline`, and tell the user what it counted.
2. Run `make debt`. Recommend one feature, and say why. Ask the user.
3. If `frontend/src/routes/` or `frontend/src/components/patterns/` is missing, the project is older than the parts this skill needs. Run `make template-news`, and bring over the router, the error screens and the design guide first, in a pull request of their own.
4. If `app.json` has no `"design"`, or `"none"`, ask one question: **keep this look, or choose a new one?** Then follow "Build it" in the `design-system` skill.
   - **Keep:** put the colours, font and corners the app has now in `index.css`, and tune the shared components until they match. Skip `make looks`.
   - **New:** use `make looks`. Say that old and new pages will differ until the last one is done.

   Either way it is a pull request of its own, before the first feature.

## 2. Record what it does

On a branch named `record/<name>`, without touching the feature's code:

1. List what people can do on the page, and what it shows when it is empty, slow, or fails. Read the code for cases nobody mentions. Show the user the list.
2. Write one browser test for each, in `frontend/e2e/<name>.spec.ts`. Find things by role and by the words on the screen, never by class or test id, so that the tests outlive the markup. They say what happens **today**, even if it looks wrong.
3. Test what each address of its API returns, in a file named `test_api.py`.
4. In each state, call `await keepPicture(page)` from `../design-scan.ts`, at 1280 and at 390 pixels wide. Answer the API with fixed data through `page.route`, and fix the clock with `page.clock` if a date shows. Otherwise the pictures differ each time.
5. Run `make pictures name=<name> save=before`, and open the pictures. Run it again: `git status` must show no changed picture.
6. Run `make verify`. List anything that looks like a bug, and ask what to do. Do not fix it here.

Stop until this is on the main branch. The tests are worth little if they were never run against the old code.

## 3. Refactor

On a branch named `refactor/<name>`. The name matters: on it, the diff check fails when a recorded test, an answer of the API or the database changes.

1. **Move.** Put the code in `features/<name>/` on both sides. Run `make baseline`, so that the old counts move with the files.
2. **Backend.** Give each address typed inputs and outputs. Keep rules in the service and SQL out of the router. Then run `make api-types`, and use the generated types in the frontend.
3. **Screen.** List what it is made of, and compare that with `components/ui/` and `components/patterns/`. Add what is missing with the `design-system` skill. Then replace hand-made controls, own colours and own stylesheets. The screen keeps only layout.
4. **Split** files that do several jobs. Delete what nothing uses.
5. **Count.** `make debt name=<name>` must end at nothing. If one is left, say which and why.
6. In the browser test, change `keepPicture` to `expectCleanDesign`. The diff check allows that one edit, and new tests.

Work in small steps, and run `make verify-fast` after each. If a recorded test fails, the code is wrong, not the test. If you believe the test is wrong, stop and ask.

## 4. Compare

1. Run `make pictures name=<name> save=after`, and open `design/<name>/compare.html`. In Sutra, open it with `sutra open`.
2. Explain each difference in one line: wanted, because it now uses a shared part, or a mistake. Fix the mistakes.
3. Show the user, and stop until they approve.
4. Run `make baseline`, then `make verify`.

## 5. Offer a redesign

Ask once whether the user also wants a new layout for this page. If not, stop here. If so, it is a pull request of its own, on a branch named `redesign/<name>`, after the refactor is on the main branch. Use the `product-ux` skill for what the page is for, and section 3 of the `build-feature` skill for the screen. Its tests may change: say which, and why.

## Reply with

What moved, the old problems before and after, each visible difference, the bugs you found and left alone, and what was not verified.
