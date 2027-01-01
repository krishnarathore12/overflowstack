---
name: build-feature
description: Build a new feature end to end, from the request to a working screen with data behind it. Use when the user asks for a new kind of thing to store, list, create or manage, a new page with its own data, or anything that would start with `make feature`.
---

# Build a feature

`make feature` copies a small sample, notes, from `scripts/sample/`. The sample lists, adds and removes things with a title, with Undo, so most of the work is making the copy describe the real thing.

## 1. Say what it is for

If `app.json` has `"design": "none"`, use the `design-system` skill first, wait for the user's approval, and come back.

Use the `product-ux` skill. It saves a brief in `design/<plural>/brief.md`, with the names of the browser tests, and stops for the user's approval. If the user says to skip the brief, show only the names of the tests, one per thing the user must be able to do, plus one for what must be refused.

## 2. Create it

Run `make feature name=<plural>`, with `_` between words, such as `line_items`. It prints the singular it worked out; if that is wrong, undo and run it again with `singular=<one>`. Words the code already uses, such as `returns`, are refused: pick a more exact name.

Then run `make api-types`, and link to the page in the header, in `frontend/src/routes/__root.tsx`.

Read the header test in `frontend/e2e/<plural>.spec.ts`, called "<plural> can be opened from the header". It must find a link to this page in the main navigation, by the exact text you gave the link, click it and see this page's heading. If `make feature` printed a NOTE, the sample uses a part this project no longer has: use what replaced it.

Leave the rest of the backend as it was copied until the user has approved the screen.

## 3. Show the screen first, with made-up data

1. **Layouts, only in Sutra.** You are in Sutra when `SUTRA_PANEL_HANDLE` is set or you have its tools. Run `make canvas name=<plural>`. It makes `design/<plural>.design`, which git ignores, with one empty screen and, in `parts/`, the HTML of every component and pattern in the design guide, with each dialog, menu and select open. Draw two or three layouts as screens of that design from those parts and the design system's classes, and let the user pick. Run it again after each drawing: it adds the style of the classes you used, changes no drawing, and names a class that has no style. If a part is missing, add it with `make component` and to the guide, delete `parts/` and run it again. Anywhere else, draw nothing: if there is a real choice, describe the layouts in a few lines and ask.
2. **Made-up data.** Put the types, the data and the functions of `api.ts` in one file, `frontend/src/features/<plural>/sample.ts`, and import them from there in `hooks.ts` and the components. Include one very long name.

   ```ts
   export type Refund = { id: number; customer: string; amount: string }

   globalThis.addEventListener('hashchange', () => globalThis.location.reload())

   export function listRefunds(): Promise<{ items: Refund[]; pages: number }> {
     const state = globalThis.location.hash
     if (state === '#error') return Promise.reject(new ApiError(new Response(null, { status: 500 })))
     const items = state === '#empty' ? [] : refunds
     return Promise.resolve({ items, pages: items.length > 0 ? 1 : 0 })
   }
   ```

3. **Screen.** Before writing it, list the components it needs and compare them with `frontend/src/components/ui/` and `frontend/src/components/patterns/`. Prefer a shadcn component to building one, such as tabs to toggled buttons. Add the missing ones with the `design-system` skill first. Keep filters and page numbers in the address, through the route's search schema. Change the copied unit tests to match.
4. **Browser test.** In `frontend/e2e/<plural>.spec.ts`, make each test whose name ends in "looks right" pass on this screen: with data, at `#empty` and at `#error`, on a desktop and a phone. Only these run while there is a `sample.ts`, and they need no database. Let them answer the API with the same data as `sample.ts`, so that the pictures stay the same later. The other copied tests can wait.
5. **Look.** Run `make screen name=<plural>`, open its pictures, and fix what is wrong. Then walk through the page as section 4 of the `product-ux` skill says.
6. **Ask.** Run `make verify-fast`, start `make dev-web`, and ask the user to open `/<plural>`, `/<plural>#empty` and `/<plural>#error`. Do not use `make dev` yet, because it would apply the copied migration. Stop until they approve. Then run `make screen-approved name=<plural>`, never on your own judgment.

`make verify` fails while a `sample.ts` is left, so say "not verified" until the real data is in.

## 4. Make it real, in this order

1. **Model.** Replace `title` with the real fields, and keep `removed_at`. Put each limit in the database too, as the sample does with `CheckConstraint`. Index the columns you filter or sort by, and foreign keys.
2. **Migration.** Run `make migration m="add <plural>"`, then read the file. A rename shows up as a drop and an add, which loses the data: rewrite it as a rename.
3. **Schemas, service, router.** A route for one item answers 404 when it is missing, and declares that response. Lists go through `paginate` in `app/core/pages.py`.
4. **API types.** Run `make api-types`.
5. **Real data.** Make `schema.ts` and `api.ts` describe the real API, import from them in `hooks.ts` and the components, and delete `sample.ts`. Do not change the layout the user approved.
6. **Tests.** Turn the names from step 1 into real tests. Keep the ones that end in "looks right", with their names and their data, and run `make screen name=<plural>`: it lists what differs from the pictures the user approved.

## What the sample does not show

- **Edit.** After each change, cancel and then invalidate the query key the list uses, as `useCreateNote` does. Without the cancel, a list that is still loading keeps its old answer.
- **Removing what cannot come back.** The sample offers Undo in the row, because the server can restore. Where it cannot, such as money sent or an account closed, drop Undo and ask first in a dialog. Removed rows stay in the database: for anything personal, ask the user how long they stay, since people may have the right to real deletion, and write the answer in the brief.
- **A page for one item.** Add `frontend/src/routes/<plural>_.$id.tsx`, then run `make routes`. In the list, make the row's title an `OpenLink` to it. When the error is an `ApiError` with status 404, return `<NotFoundScreen />`.
- **Links between features.** Backend features cannot import each other. Point at the other table by name, `ForeignKey("customers.id")`, and pass ids between services. If two features need the same code, move it to `app/core`.
- **On the frontend**, import another feature only from `@/features/<name>`.
- **A component you do not have.** Add it with `make component name=<component>`, never with `shadcn add` itself, then style it as the `design-system` skill says.

## When something fails

Run `make logs errors=1` for what the backend did, or `make logs request=<id>` with the request ID from the screen or the response header. Failed browser tests print it for you. Log what a step decided with `structlog.stdlib.get_logger(__name__)`; the request ID is added by itself. Never log what a user typed.

## 5. Finish

1. Delete what is left of the sample: fields, messages and tests that make no sense for this feature.
2. Use the `review-ui` skill, which also compares the screen with the pictures the user approved.
3. Run `make verify`. Verified means it passed. If the database or browser tests could not run, say "not verified" and why.
4. If this is the first real feature and Notes is still in the app, offer to delete it with `make remove-notes`. Only do it when the user agrees.
