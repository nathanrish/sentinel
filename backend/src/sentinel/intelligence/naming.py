"""Which spellings name the same vendor or product (ADR-025). Nothing here reads the database."""

import re
import unicodedata
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum

# Words that say what kind of company it is. "Foundation" or "Networks" can tell two vendors apart.
_LEGAL_FORMS = {
    *("ab", "ag", "bv", "co", "company", "corp", "corporation", "gmbh", "inc", "incorporated", "kg", "kk"),
    *("limited", "llc", "ltd", "nv", "oy", "plc", "pty", "sa", "sarl", "se", "spa", "srl"),
}
_PLACEHOLDERS = {"", "na", "none", "unknown", "unspecified", "various"}
_DIGITS_APART = re.compile(r"(?<=\d)[^\w+#]+(?=\d)")
# "+" and "#" tell products apart, as in Notepad and Notepad++.
_NOT_COMPARED = re.compile(r"[^\w+#.]+|_+|(?<!\d)\.|\.(?!\d)")


class MergeMethod(StrEnum):
    # The names differ only in case, spacing, punctuation, legal form or the vendor's name before a product.
    SPELLING = "spelling"
    # A person compared the names. The reason says what they found.
    REVIEW = "review"


@dataclass(frozen=True, slots=True)
class SameVendor:
    """A reviewed decision that names mean one vendor. The first is the one to show."""

    names: tuple[str, ...]
    reason: str
    url: str


@dataclass(frozen=True, slots=True)
class Separate:
    """A reviewed decision that a spelling stands alone. It takes back a merge by spelling."""

    vendor: str
    product: str | None
    reason: str


@dataclass(frozen=True, slots=True)
class Name:
    id: int
    text: str
    # How many CVEs use it, by whether KEV does.
    in_kev: bool
    uses: int


@dataclass(frozen=True, slots=True)
class Merge:
    entity_id: int
    into_id: int
    method: MergeMethod
    reason: str
    source_url: str | None = None


def names_nothing(name: str) -> bool:
    """Whether a source filled in the field without naming a vendor or product."""
    return fold(name) in _PLACEHOLDERS or re.match(r"multiple\b", name.strip(), re.IGNORECASE) is not None


def vendor_key(name: str) -> str:
    """Two vendors with the same key are the same vendor, spelt differently."""
    words = re.split(r"[\s,_]+", name.strip())
    while len(words) > 1 and fold(words[-1]) in _LEGAL_FORMS | {""}:
        words.pop()
    return fold(" ".join(words)) or name


def product_key(name: str, vendor_keys: Collection[str]) -> str:
    """Two products of one vendor with the same key are the same product, spelt differently."""
    words = name.split()
    for count in range(len(words) - 1, 0, -1):
        if vendor_key(" ".join(words[:count])) in vendor_keys:
            return product_key(" ".join(words[count:]), vendor_keys)
    return fold(name) or name


def fold(name: str) -> str:
    """The form in which names are compared, without case, spaces and most punctuation."""
    text = unicodedata.normalize("NFKC", re.sub("[™®©]", "", name)).casefold()
    return _NOT_COMPARED.sub("", _DIGITS_APART.sub(".", text))


def merge_vendors(
    names: Collection[Name],
    same: Iterable[SameVendor],
    separate: Iterable[Separate],
    current: Mapping[int, int],
) -> list[Merge]:
    """Merge the spellings of each vendor. `current` holds the merges so far, by the merged ID."""
    decisions = {vendor_key(name): decision for decision in same for name in decision.names}
    alone = {item.vendor for item in separate if item.product is None}
    groups: dict[str, list[Name]] = {}
    for name in names:
        if name.text in alone:
            continue
        key = vendor_key(name.text)
        if key in decisions:
            key = vendor_key(decisions[key].names[0])
        groups.setdefault(key, []).append(name)

    merges = []
    for key, members in groups.items():
        # A reviewed decision also says which name to show.
        shown = [name for name in members if vendor_key(name.text) == key]
        root = _most_used(shown or members, current)
        for name in members:
            if name.id == root.id:
                continue
            if vendor_key(name.text) == vendor_key(root.text):
                merges.append(_by_spelling(name, root))
            else:
                decision = decisions[vendor_key(name.text)]
                merges.append(Merge(name.id, root.id, MergeMethod.REVIEW, decision.reason, decision.url))
    return merges


def merge_products(
    products: Mapping[int, Collection[Name]],
    vendor_names: Mapping[int, Collection[str]],
    separate: Iterable[Separate],
    current: Mapping[int, int],
) -> list[Merge]:
    """Merge the spellings of each product of one vendor. Both mappings are by the vendor's shown ID."""
    alone = {(item.vendor, item.product) for item in separate}
    merges = []
    for vendor_id, names in products.items():
        spellings = vendor_names[vendor_id]
        keys = {vendor_key(spelling) for spelling in spellings}
        groups: dict[str, list[Name]] = {}
        for name in names:
            if not any((spelling, name.text) in alone for spelling in spellings):
                groups.setdefault(product_key(name.text, keys), []).append(name)
        for members in groups.values():
            root = _most_used(members, current)
            merges += [_by_spelling(name, root) for name in members if name.id != root.id]
    return merges


def _by_spelling(name: Name, root: Name) -> Merge:
    return Merge(name.id, root.id, MergeMethod.SPELLING, "The names differ only in how they are written.")


def _most_used(names: Collection[Name], current: Mapping[int, int]) -> Name:
    """The name to show. One that is already shown for others stays, so that links keep working."""
    shown = set(current.values())
    return min(
        names, key=lambda name: (name.id not in shown, not name.in_kev, -name.uses, len(name.text), name.text)
    )
