---
name: add-check
description: Turn a correction or a repeated mistake into a check that fails on its own. Use when the user corrects how code is written, says "don't do that again", "always" or "never", asks for a rule or convention, or when the same mistake shows up twice.
---

# Add a check

This project keeps rules in checks, not in documents. `AGENTS.md` fails a check if it grows. End with a check that fails on the mistake and says how to fix it.

## 1. Pin down the mistake

Write one sentence: what is wrong, and what to do instead. Find a real example in the code or in git history. If there is none, use the one the user just corrected.

Run `make check` to list the checks. If one should have caught this, fix that check instead of adding another.

## 2. Pick the first level that works

| Level | Where |
|---|---|
| Make it impossible: one owner, one way to do it, the other way deleted | the code |
| A type that does not allow it | the code |
| An existing lint rule, turned on | `frontend/.oxlintrc.json`, or `[tool.ruff.lint]` `extend-select` in `backend/pyproject.toml` |
| A forbidden import | `[[tool.importlinter.contracts]]` in `backend/pyproject.toml` |
| A code pattern in TypeScript | a new file in `frontend/.ast-grep/design/` for looks, `frontend/.ast-grep/rules/` for the rest. The classes a screen may use are a list in `frontend/own-look.ts` |
| Behaviour | a test next to the feature |
| Anything else | a script in `scripts/`, listed in `verify.project.json` |

`verify.project.json` is a list. `hint` is printed on failure. Use `fast` only if it needs no database and takes under a second.

```json
[{ "name": "no-float-money", "command": ["python3", "scripts/no_float_money.py"], "modes": ["fast", "full"], "hint": "Store money as integer cents." }]
```

Do not edit `scripts/verify.py`, `backend/ruff-base.toml` or `frontend/.oxlintrc.base.json`. The template owns them and an update replaces them.

## 3. Write the failure message

Name the file and line, say what is wrong, and name the type, function or token to use instead. The reader is an agent that sees only this message.

## 4. Prove it

1. Plant the mistake.
2. Run `make check name=<check>`. It must fail, with your message.
3. Remove the mistake and run it again. It must pass.
4. Run `make verify-fast`. If old code breaks the new rule, fix that code too.

If the check passes with the mistake planted, it does not work yet. Go back to step 2.

## Tell the user

A change to a check fails the `diff-check` job on the pull request until a person reads it and adds the `ratchet-override` label. Say so. Never add the label yourself.

## If nothing can check it

Say so and stop. Do not write the rule into a document, a comment or a skill.

## Reply with

The rule in one sentence, the level you chose and why the ones above it did not work, and the output of the failing run and the passing run.
