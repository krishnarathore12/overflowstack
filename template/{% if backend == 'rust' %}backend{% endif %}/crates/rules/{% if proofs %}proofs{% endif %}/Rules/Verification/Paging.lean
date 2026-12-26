import Rules.Extraction

open Aeneas Aeneas.Std rules.paging

namespace Proofs

theorem page_size : PAGE_SIZE.val = 20 := by simp [PAGE_SIZE]

theorem last_page : LAST_PAGE_ALLOWED.val = 10000 := by simp [LAST_PAGE_ALLOWED]

theorem page_count_value (total : U64) :
    page_count total ⦃ pages => pages.val = (total.val + 19) / 20 ⦄ := by
  unfold page_count
  have size := page_size
  step as ⟨full, h1⟩
  step as ⟨i, h2⟩
  split
  · rename_i same
    have : i.val = total.val := by rw [same]
    simp only [WP.spec_ok]
    rw [size] at h1 h2
    omega
  · step as ⟨r, h3⟩
    scalar_tac

theorem items_before_value (page : U64) (h : (page.val - 1) * 20 < 2 ^ 64) :
    items_before page ⦃ before => before.val = (page.val - 1) * 20 ⦄ := by
  unfold items_before
  have size := page_size
  split
  · simp_all
  · step as ⟨i, h1⟩
    step as ⟨r, h2⟩
    simp_all

theorem no_items_no_pages (total : U64) :
    page_count total ⦃ pages => pages.val = 0 ↔ total.val = 0 ⦄ := by
  apply WP.spec_mono (page_count_value total)
  intro pages h
  omega

theorem allowed_offsets (page : U64) (h : page.val ≤ LAST_PAGE_ALLOWED.val) :
    items_before page ⦃ before => before.val < 2 ^ 63 ⦄ := by
  have last := last_page
  apply WP.spec_mono (items_before_value page (by omega))
  intro before h
  omega

theorem one_page (total item : U64) (h : item.val < total.val) :
    page_count total ⦃ pages => ∃! page : U64,
      1 ≤ page.val ∧ page.val ≤ pages.val ∧
      items_before page ⦃ before => before.val ≤ item.val ∧ item.val < before.val + PAGE_SIZE.val ⦄ ⦄ := by
  have size := page_size
  have small := item.hBounds
  simp at small
  apply WP.spec_mono (page_count_value total)
  intro pages count
  have fits : item.val / 20 + 1 < 2 ^ 64 := by scalar_tac
  refine ⟨U64.ofNat (item.val / 20 + 1) (by scalar_tac), ⟨?_, ?_, ?_⟩, ?_⟩
  · simp
  · simp; omega
  · apply WP.spec_mono (items_before_value _ (by simp; omega))
    intro before place
    simp at place
    omega
  · rintro other ⟨first, last, place⟩
    have value := items_before_value other (by have := total.hBounds; simp at this; omega)
    obtain ⟨before, ⟨low, high⟩, exact⟩ := WP.spec_exists (WP.spec_and place value)
    apply UScalar.eq_of_val_eq
    simp
    omega

end Proofs
