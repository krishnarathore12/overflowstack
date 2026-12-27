use std::error::Error;

use regex::{Captures, Regex};

const LONGEST: usize = 40;
const SHORTEST: usize = 3;
const IRREGULAR: &[(&str, &str)] = &[
    ("analyses", "analysis"),
    ("axes", "axis"),
    ("caches", "cache"),
    ("children", "child"),
    ("cookies", "cookie"),
    ("movies", "movie"),
    ("news", "news"),
    ("people", "person"),
    ("series", "series"),
    ("species", "species"),
];
const ADDS_ES: &str = r"(?:ss|sh|ch|x|zz|ias|[^ao]us)es$";
const RESERVED: &str = "abstract alloc as async await become bool box break case catch char class const continue core crate \
    debugger default delete do dyn else enum export extends extern false final finally fn for function if impl implements \
    import in instanceof interface let loop macro match mod move mut new null option override package priv private protected \
    pub public ref result return self shared rules api static std str string struct super switch this throw trait true try \
    type typeof union unsafe unsized use var vec virtual void where while with yield \
    button client component created current empty error field filter form hint id input item label link list message \
    navigate page query request response route router row schema search service session skeleton statement title";
const CODE_WORDS: &str =
    " as await const from function import in let new of return type typeof var void ";

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Spelling {
    words: Vec<String>,
}

fn capitalized(word: &str) -> String {
    let mut letters = word.chars();
    letters
        .next()
        .map(|first| first.to_uppercase().chain(letters).collect())
        .unwrap_or_default()
}

impl Spelling {
    fn of(text: &str) -> Self {
        Self {
            words: text.split(['_', '-']).map(ToOwned::to_owned).collect(),
        }
    }

    pub fn snake(&self) -> String {
        self.words.join("_")
    }

    pub fn kebab(&self) -> String {
        self.words.join("-")
    }

    pub fn prose(&self) -> String {
        self.words.join(" ")
    }

    fn pascal(&self) -> String {
        self.words.iter().map(|word| capitalized(word)).collect()
    }

    fn camel(&self) -> String {
        let rest = self.words.iter().skip(1).map(|word| capitalized(word));
        self.words.iter().take(1).cloned().chain(rest).collect()
    }
}

pub struct Names {
    pub plural: Spelling,
    pub singular: Spelling,
}

fn one_of(plural: &str) -> Result<String, regex::Error> {
    let known = IRREGULAR.iter().find(|(many, _)| *many == plural);
    if let Some((_, one)) = known {
        return Ok((*one).to_owned());
    }
    if let Some(start) = plural.strip_suffix("ies").filter(|start| start.len() > 1) {
        return Ok(format!("{start}y"));
    }
    let ending = if Regex::new(ADDS_ES)?.is_match(plural) {
        "es"
    } else {
        "s"
    };
    Ok(plural.strip_suffix(ending).unwrap_or(plural).to_owned())
}

impl Names {
    pub fn choose(plural: &str, singular: &str) -> Result<Self, Box<dyn Error>> {
        let shape = Regex::new(r"^[a-z]+(?:[_-][a-z]+)*$")?;
        let last = plural.rfind(['_', '-']).map_or(0, |at| at + 1);
        let singular = if singular.is_empty() {
            format!("{}{}", &plural[..last], one_of(&plural[last..])?)
        } else {
            singular.to_owned()
        };
        let fits = |text: &str, shortest: usize| {
            shape.is_match(text) && (shortest..=LONGEST).contains(&text.len())
        };
        if !fits(plural, SHORTEST) || !fits(&singular, SHORTEST - 1) {
            return Err(
                "Give a plural lowercase name, with _ between words, for example: \
                make feature name=invoices, or make feature name=line_items"
                    .into(),
            );
        }
        let names = Self {
            plural: Spelling::of(plural),
            singular: Spelling::of(&singular),
        };
        if names.plural == names.singular {
            return Err(format!(
                "'{plural}' needs a singular form: make feature name={plural} singular=..."
            )
            .into());
        }
        for text in [plural, &singular] {
            if RESERVED.split_whitespace().any(|word| word == text) {
                return Err(format!(
                    "'{text}' already means something in the code, so a feature cannot use it. \
                    Use a more exact name, such as: make feature name=customer_{plural}"
                )
                .into());
            }
        }
        Ok(names)
    }

    pub fn rename(&self, text: &str, typescript: bool) -> Result<String, regex::Error> {
        let places = Places::new(typescript)?;
        let renamed = Regex::new("[Nn]otes?")?.replace_all(text, |found: &Captures| {
            let whole = &found[0];
            let (start, end) = found
                .get(0)
                .map_or((0, 0), |place| (place.start(), place.end()));
            let name = if whole.ends_with('s') {
                &self.plural
            } else {
                &self.singular
            };
            places.spelling(name, whole, &text[..start], &text[end..])
        });
        Ok(renamed.into_owned())
    }
}

struct Places {
    typescript: bool,
    folder: Regex,
    value: Regex,
    word_before: Regex,
    ends_a_line_of_text: Regex,
}

impl Places {
    fn new(typescript: bool) -> Result<Self, regex::Error> {
        Ok(Self {
            typescript,
            folder: Regex::new(r"(features[/.]|e2e/)$")?,
            value: Regex::new(r"\b(FROM|INTO|JOIN|TABLE|UPDATE)\s+$|[?&]\w+=$")?,
            word_before: Regex::new(r"([A-Za-z]+)\s+$")?,
            ends_a_line_of_text: Regex::new(r"^[.…]?\s*(<|\n[^\n]*<|$)")?,
        })
    }

    fn is_prose(&self, left: &str, right: &str) -> bool {
        let line = left.rsplit('\n').next().unwrap_or_default();
        if !self.typescript {
            return line.trim_start().starts_with("///")
                || line.matches('"').count() % 2 == 1 && !line.ends_with('{');
        }
        if let Some(word) = self.word_before.captures(left) {
            return !CODE_WORDS.contains(&format!(" {} ", &word[1]));
        }
        if left.ends_with(['\'', '"', '`']) {
            return right.starts_with(' ');
        }
        line.trim().is_empty() && self.ends_a_line_of_text.is_match(right)
    }

    fn spelling(&self, name: &Spelling, whole: &str, left: &str, right: &str) -> String {
        let near = left
            .char_indices()
            .rev()
            .nth(200)
            .map_or(left, |(at, _)| &left[at..]);
        let is_word = |letter: char| letter.is_alphanumeric() || letter == '_';
        if whole.starts_with('N') {
            let alone = !left.ends_with(is_word) && !right.starts_with(is_word);
            return if alone && whole.ends_with('s') {
                capitalized(&name.prose())
            } else {
                name.pascal()
            };
        }
        let quoted = left.ends_with(['\'', '"']) && right.starts_with(['\'', '"']);
        if left.ends_with('_') || right.starts_with('_') || self.folder.is_match(near) {
            name.snake()
        } else if right.starts_with(|letter: char| letter.is_ascii_uppercase()) {
            name.camel()
        } else if left.ends_with(['-', '/']) || right.starts_with('-') {
            name.kebab()
        } else if quoted || self.value.is_match(near) {
            name.snake()
        } else if self.is_prose(near, right) {
            name.prose()
        } else if self.typescript {
            name.camel()
        } else {
            name.snake()
        }
    }
}

#[cfg(test)]
mod tests {
    use super::Names;

    fn singular(plural: &str) -> Option<String> {
        Names::choose(plural, "")
            .ok()
            .map(|names| names.singular.prose())
    }

    #[test]
    fn the_singular_follows_english_spelling() {
        let names = [
            "invoices",
            "categories",
            "addresses",
            "statuses",
            "houses",
            "line_items",
        ];
        let expected = [
            "invoice",
            "category",
            "address",
            "status",
            "house",
            "line item",
        ];
        assert_eq!(
            names.map(singular),
            expected.map(|name| Some(name.to_owned()))
        );
    }

    #[test]
    fn names_that_would_not_compile_are_refused() {
        assert_eq!(
            ["returns", "cases", "news", "links", "Invoices", "a__b"].map(singular),
            [const { None }; 6]
        );
    }

    #[test]
    fn two_words_are_spelled_as_each_place_needs() {
        let places = [
            (
                true,
                "const notes = useNotes(search)",
                "const lineItems = useLineItems(search)",
            ),
            (
                true,
                "<h1>Could not load notes.</h1>",
                "<h1>Could not load line items.</h1>",
            ),
            (
                true,
                "from './note-form' to '/notes'",
                "from './line-item-form' to '/line-items'",
            ),
            (
                true,
                "'notes can be opened', 'Notes'",
                "'line items can be opened', 'Line items'",
            ),
            (
                true,
                "'/notes?q=note', { q: 'note' }",
                "'/line-items?q=line_item', { q: 'line_item' }",
            ),
            (
                false,
                "INSERT INTO notes (title)",
                "INSERT INTO line_items (title)",
            ),
            (
                false,
                "Ok(note) NoteRead create_note",
                "Ok(line_item) LineItemRead create_line_item",
            ),
            (false, "/// Create a note.", "/// Create a line item."),
        ];
        for (typescript, old, new) in places {
            let names = Names::choose("line_items", "").expect("a good name");
            assert_eq!(names.rename(old, typescript).as_deref(), Ok(new));
        }
    }
}
