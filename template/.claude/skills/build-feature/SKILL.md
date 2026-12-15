---
name: build-feature
description: Build a new feature end to end, from the request to a working screen with data behind it. Use when the user asks for a new kind of thing to store, list, create or manage, a new page with its own data, or anything that would start with `make feature`.
---

# Build a feature

`make feature` copies the notes sample. The sample only lists and creates things with a title, so most of the work is making the copy describe the real thing.

## 1. Say what it must do

Before any code, write the names of the browser tests, one per thing the user must be able to do, plus one for what must be refused. Show them in your first message. If the request leaves open something that changes the stored data, ask now. Otherwise choose and say what you chose.

## 2. Create it

Run `make feature name=<plural>`, adding `singular=<one>` when it is not the name minus "s". The name is lowercase letters only.

## 3. Make it real, in this order

1. **Model.** Replace `title` with the real fields. Put each limit in the database too, as the sample does with `CheckConstraint`. Index the columns you filter or sort by, and foreign keys.
2. **Migration.** Run `make migration m="add <plural>"`, then read the file. A rename shows up as a drop and an add, which loses the data: rewrite it as a rename.
3. **Schemas, service, router.** A route for one item answers 404 when it is missing, and declares that response. A list that can grow takes a limit.
4. **API types.** Run `make api-types`.
5. **Screen.** Show it in `frontend/src/app.tsx`.
6. **Tests.** Turn the names from step 1 into real tests. Keep the design scans.

## What the sample does not show

- **Edit and delete.** Confirm a delete, or offer undo. After each change, invalidate the same query key the list uses.
- **Links between features.** Backend features cannot import each other. Point at the other table by name, `ForeignKey("customers.id")`, and pass ids between services. If two features need the same code, move it to `app/core`.
- **On the frontend**, import another feature only from `@/features/<name>`.
- **shadcn/ui.** Run its commands inside `frontend/`, where `components.json` is: `pnpm exec shadcn add <component>`.

## 4. Finish

1. Delete what is left of the sample: fields, messages and tests that make no sense for this feature.
2. Use the `review-ui` skill.
3. Run `make verify`. Verified means it passed. If the database or browser tests could not run, say "not verified" and why.
