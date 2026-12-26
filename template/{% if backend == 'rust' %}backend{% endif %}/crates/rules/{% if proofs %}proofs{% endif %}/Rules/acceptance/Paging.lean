import Rules.Verification.Paging

open Aeneas Aeneas.Std rules.paging

namespace Claims

/-- Counting the pages never crashes, and every item is on exactly one page between the first and the last. -/
theorem every_item_is_on_exactly_one_page (total item : U64) (h : item.val < total.val) :
    page_count total ⦃ pages => ∃! page : U64,
      1 ≤ page.val ∧ page.val ≤ pages.val ∧
      items_before page ⦃ before => before.val ≤ item.val ∧ item.val < before.val + PAGE_SIZE.val ⦄ ⦄ :=
  Proofs.one_page total item h

/-- There are no pages exactly when there are no items. -/
theorem no_pages_only_when_there_are_no_items (total : U64) :
    page_count total ⦃ pages => pages.val = 0 ↔ total.val = 0 ⦄ :=
  Proofs.no_items_no_pages total

/-- The offset of every page the API allows is computed without overflow and fits in the database's bigint. -/
theorem offsets_of_allowed_pages_fit_in_the_database (page : U64) (h : page.val ≤ LAST_PAGE_ALLOWED.val) :
    items_before page ⦃ before => before.val < 2 ^ 63 ⦄ :=
  Proofs.allowed_offsets page h

end Claims
