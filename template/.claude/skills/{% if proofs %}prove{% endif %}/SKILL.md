---
name: prove
description: Prove in Lean that a business rule holds for every possible input. Use when the user asks for a proof or a guarantee, when a rule about money, permissions, limits or status changes must never be wrong, or when `lean-proofs` or `lean-translation` fails.
---

# Prove a rule

A test tries some inputs. A proof covers all of them. Hax translates `backend/crates/rules/` to Lean, you prove claims about the translation, and `make verify` checks them on every push.

The folders below are in `backend/crates/rules/proofs/Rules/`.

| Folder | Whose it is |
|---|---|
| `acceptance/` | The user's. It holds the claims. You cannot edit it, and must not try to |
| `Verification/` | Yours. It holds the proofs |
| `Extraction/` | Written by `make proofs`. Never edit it |

## 1. Say the rule

Write one sentence that must be true for every input, and three examples, one of them at an edge. If you cannot, ask the user what should happen. The sentence must be able to be false: "never below zero" says nothing about a `u64`, but "never more than the old price" does.

Decide whether a proof is worth it. It is for rules made of numbers, choices and states. For text, dates, SQL or screens, write a test instead and say so.

## 2. Write the rule in Rust

Put it in `backend/crates/rules/`, as a function that takes values and returns a value. Use whole numbers, structs and enums. Keep text, floats, async code and other packages out. Use plain `if` and arithmetic: `if a > b { 0 } else { b - a }` is easy to prove, `b.saturating_sub(a)` is not, because `step` knows nothing about most standard library helpers.

Add a proptest for the same sentence. Mix everyday values with the whole range, as in `prop_oneof![0_u64..=100, any::<u64>()]`. With `any::<u64>()` alone, a percent is almost never below 100 and the test checks nothing.

Run `make proofs`. If Hax cannot translate the function, make the function simpler.

## 3. Prove it

Write the theorem in `Verification/<Topic>.lean` and import that file in `../Rules.lean`. Follow `Paging.lean`, and start with the exact value the function returns, because other claims follow from it.

`f x ⦃ r => P r ⦄` means: `f x` never panics or overflows, and its result `r` satisfies `P`.

| The goal | Try |
|---|---|
| Starts with the function's name | `unfold name` |
| Has `let y ← a * b` | `step as ⟨y, h⟩`. If it also asks you to show that nothing overflows, that goal comes first: close it under its own `·` |
| Has an `if` or a `match` | `split` |
| Has `let y ← if ...` | Prove the `if` in its own theorem with `split`, then `step with that_theorem as ⟨y, h⟩`. Writing `ok` needs `open Aeneas.Std.RustM` |
| Is about whole numbers | `omega`, after turning constants into numbers with `rw` or `simp` |
| Multiplies two variables | `omega` cannot. Use `calc` with `Nat.mul_le_mul`, `Nat.div_add_mod` or `ring` |
| Follows from a theorem you have | `apply WP.spec_mono (that_theorem x)` |

To check one file quickly, run this in `backend/crates/rules/proofs/`: `~/.elan/bin/lake --packages=.lake/libraries.json env lean Rules/Verification/<Topic>.lean`. No output means it is proved. `make proofs` builds every file in `Verification/`, also before there is a claim for it.

When a step fails, read the values Lean prints. They are either a fact you forgot to give it, or an input that breaks the rule. Run the Rust function on them to find out which.

- **The function is wrong and the sentence is right:** fix the function, keep the input as a test example, and tell the user what you found. Delete the `proptest-regressions/` folder once the example is there.
- **The sentence itself is false or unclear: stop.** Show the user the input, what the function returns and what the sentence promised. Never change the sentence to fit the code.

If the same goal still fails after five different attempts, stop and show it. Never use `sorry`, `axiom`, `native_decide` or `set_option debug`.

## 4. Ask the user to add the claim

Until it is in `acceptance/`, nothing stops a later change from weakening it. Show the user the sentence and the complete text for `acceptance/<Topic>.lean`, in the form of `acceptance/Paging.lean`: a plain-English comment in `/-- ... -/`, the statement in full, and `:= Proofs.<name>` as its proof. Ask whether the statement says what they mean, and to save it themselves.

## 5. Finish

After the user adds the claim, import it in `../Rules.lean`, run `make proofs`, then `make verify`. The number of proved claims must have gone up.

## Reply with

The sentence, the claim, the output of `make proofs`, and what is not covered: the translation is trusted, and so is every caller that passes values in.
