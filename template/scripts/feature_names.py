from __future__ import annotations

import builtins
import keyword
import re
from dataclasses import dataclass

SAMPLE = re.compile(r"[Nn]otes?")
NAME = re.compile(r"[a-z]+(?:[_-][a-z]+)*")
SHORTEST, LONGEST = 3, 40
IRREGULAR = {
    "analyses": "analysis", "axes": "axis", "caches": "cache", "children": "child", "cookies": "cookie", "movies": "movie",
    "news": "news", "people": "person", "series": "series", "species": "species",
}
ADDS_ES = re.compile(r"(?:ss|sh|ch|x|zz|ias|(?<![ao])us)es$")
OTHER_LANGUAGES = set(
    "abstract as async await become box break case catch class const continue crate debugger default delete do dyn else enum "
    "export extends extern false final finally fn for function if impl implements import in instanceof interface let loop "
    "macro match mod move mut new null override package priv private protected pub public ref return self static struct "
    "super switch this throw trait true try type typeof unsafe unsized use var virtual void where while with yield".split()
)
TAKEN_BY_THE_SAMPLE = set(
    "button client component created current empty error field filter form hint id input item label link list message "
    "navigate page query request response route router row schema search service session skeleton statement title".split()
)
RESERVED = {*keyword.kwlist, *dir(builtins), *OTHER_LANGUAGES, *TAKEN_BY_THE_SAMPLE}
CODE_WORDS = r"as|await|const|from|function|import|in|let|new|of|return|type|typeof|var|void"


class NameProblem(Exception):
    pass


@dataclass(frozen=True)
class Spelling:
    words: tuple[str, ...]

    @property
    def snake(self) -> str:
        return "_".join(self.words)

    @property
    def kebab(self) -> str:
        return "-".join(self.words)

    @property
    def pascal(self) -> str:
        return "".join(word.capitalize() for word in self.words)

    @property
    def camel(self) -> str:
        return self.words[0] + "".join(word.capitalize() for word in self.words[1:])

    @property
    def prose(self) -> str:
        return " ".join(self.words)


def one_of(plural: str) -> str:
    if plural in IRREGULAR:
        return IRREGULAR[plural]
    if plural.endswith("ies") and len(plural) > 4:
        return plural.removesuffix("ies") + "y"
    if ADDS_ES.search(plural):
        return plural.removesuffix("es")
    return plural.removesuffix("s")


def spelled(text: str) -> Spelling:
    return Spelling(tuple(re.split(r"[_-]", text)))


def check(plural: str, singular: str) -> None:
    for text in (plural, singular):
        if not NAME.fullmatch(text) or not SHORTEST - 1 <= len(text) <= LONGEST or len(plural) < SHORTEST:
            message = (
                "Give a plural lowercase name, with _ between words, for example: "
                "make feature name=invoices, or make feature name=line_items"
            )
            raise NameProblem(message)
    if spelled(plural) == spelled(singular):
        message = f"'{plural}' needs a singular form: make feature name={plural} singular=..."
        raise NameProblem(message)
    for text in (plural, singular):
        if text in RESERVED:
            message = (
                f"'{text}' already means something in the code, so a feature cannot use it. "
                f"Use a more exact name, such as: make feature name=customer_{plural}"
            )
            raise NameProblem(message)


def names_for(plural: str, singular: str) -> tuple[Spelling, Spelling]:
    chosen = singular
    if not chosen:
        *before, last = re.split(r"([_-])", plural)
        chosen = "".join(before) + one_of(last)
    check(plural, chosen)
    return spelled(plural), spelled(chosen)


def is_prose(left: str, right: str, *, typescript: bool) -> bool:
    if not typescript:
        line = left.rsplit("\n", 1)[-1]
        return line.lstrip().startswith("///") or (line.count('"') % 2 == 1 and not line.endswith("{"))
    word_before = re.search(r"([A-Za-z]+)\s+$", left)
    if word_before:
        return not re.fullmatch(CODE_WORDS, word_before.group(1))
    if re.search(r"['\"`]$", left):
        return right.startswith(" ")
    return bool(re.search(r"(^|\n)\s*$", left) and re.match(r"[.…]?\s*(<|\n[^\n]*<|$)", right))


def spelling_at(name: Spelling, found: re.Match[str], text: str, *, typescript: bool) -> str:
    left, right = text[max(0, found.start() - 200) : found.start()], text[found.end() : found.end() + 80]
    if found.group()[0] == "N":
        alone = not re.search(r"\w$", left) and not re.match(r"\w", right)
        return name.prose.capitalize() if alone and found.group().endswith("s") else name.pascal
    if left.endswith("_") or right.startswith("_") or re.search(r"(features[/.]|e2e/)$", left):
        return name.snake
    if re.match(r"[A-Z]", right):
        return name.camel
    if left.endswith(("-", "/")) or right.startswith("-"):
        return name.kebab
    if re.search(r"\b(FROM|INTO|JOIN|TABLE|UPDATE)\s+$|[?&]\w+=$", left) or (re.search(r"['\"]$", left) and re.match(r"['\"]", right)):
        return name.snake
    if is_prose(left, right, typescript=typescript):
        return name.prose
    return name.camel if typescript else name.snake


def rename(text: str, plural: Spelling, singular: Spelling, *, typescript: bool = False) -> str:
    return SAMPLE.sub(
        lambda found: spelling_at(plural if found.group().endswith("s") else singular, found, text, typescript=typescript),
        text,
    )
