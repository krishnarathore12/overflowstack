pub use rules::paging::{LAST_PAGE_ALLOWED, page_count};
use rules::paging::{PAGE_SIZE, items_before};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Window {
    pub limit: i64,
    pub offset: i64,
}

pub const fn first_page() -> u64 {
    1
}

pub fn window(page: u64) -> Result<Window, std::num::TryFromIntError> {
    Ok(Window {
        limit: i64::try_from(PAGE_SIZE)?,
        offset: i64::try_from(items_before(page))?,
    })
}

pub fn pages_for(total: i64) -> u64 {
    page_count(total.unsigned_abs())
}
