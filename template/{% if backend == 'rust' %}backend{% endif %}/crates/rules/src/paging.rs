pub const PAGE_SIZE: u64 = 20;
pub const LAST_PAGE_ALLOWED: u64 = 10_000;

pub fn page_count(total: u64) -> u64 {
    let full = total / PAGE_SIZE;
    if full * PAGE_SIZE == total {
        full
    } else {
        full + 1
    }
}

pub fn items_before(page: u64) -> u64 {
    if page == 0 { 0 } else { (page - 1) * PAGE_SIZE }
}

#[cfg(test)]
mod tests {
    use proptest::prelude::*;

    use super::{LAST_PAGE_ALLOWED, PAGE_SIZE, items_before, page_count};

    #[test]
    fn twenty_items_fill_one_page_and_one_more_starts_the_next() {
        assert_eq!([0, 1, 20, 21].map(page_count), [0, 1, 1, 2]);
    }

    proptest! {
        #[test]
        fn every_item_is_on_exactly_one_page(total in 1_u64..200_000, chosen in any::<u64>()) {
            let item = chosen % total;
            let pages = (1..=page_count(total))
                .filter(|&page| (items_before(page)..items_before(page) + PAGE_SIZE).contains(&item))
                .count();
            prop_assert_eq!(pages, 1);
        }

        #[test]
        fn the_offset_of_an_allowed_page_fits_in_the_database_type(page in 1..=LAST_PAGE_ALLOWED) {
            prop_assert!(i64::try_from(items_before(page)).is_ok());
        }
    }
}
