"""Per-language data registry for transforms.

Every language plugs in a `LanguageData` instance describing the lexicons,
regexes, and lookup tables that the parameterized transforms in
`extended_wer_normalizer.transforms` consume. Currently registered: en, de, fr.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from re import Pattern


@dataclass(frozen=True)
class LanguageData:
    """All language-specific data the transform classes need.

    Currency plural maps are explicit (no "+s" fallback) so each language can
    encode its own pluralization rules — e.g. German leaves most currency units
    invariant ("fünf Euro", not "fünf Euros").

    Compound-number conversion (`CompoundSpokenNumbersToDigits`) is keyed off
    `code` directly: the transform delegates to `text2num.alpha2digit`, which
    embeds the per-language number grammar.

    `currency_symbol_trailing` is the language's written convention: "20 €"
    (de, fr) rather than "$20" (en). Both forms are recognized; the flag only
    decides which reading wins when a symbol sits between two numbers
    ("5 € 20 Stück").

    `currency_conjunction` is the word speakers put between the major and
    minor amount ("five dollars and ninety nine cents"); written amounts
    never produce it, so `DropCurrencyConjunction` removes it.

    `thousands_separators` lists the characters that group digits in written
    numbers ("12,500" / "12.500" / "12 500"); `decimal_word` is the spoken
    decimal point ("point" / "komma" / "virgule"), the canonical form both
    "3.5" and "three point five" normalize to.

    `spelling_variants` maps dialect spellings to one canonical form
    (English: British → American; German: joined → split, "nochmal" →
    "noch mal"). Languages without such a map leave it
    empty, making `NormalizeSpellingVariants` a no-op for them.

    `name_variants` maps spellings of the same given name to one canonical
    spelling ("stephen" → "steven"); empty means `NormalizeNameVariants` is
    a no-op.

    `hyphen_joined_prefixes`, `hyphenated_compounds` and `open_compounds`
    map compounds to their closed spelling ("e-mail", "set-up", "back seat"
    → "email", "setup", "backseat"); see `en_compound_spellings`. Empty
    means `JoinHyphenatedCompounds` / `JoinOpenCompounds` are no-ops.

    `colloquial_forms` maps spoken short forms to their full written form
    ("hab" → "habe", "gibts" → "gibt es", "okay" → "ok"); empty means
    `NormalizeColloquialForms` is a no-op.
    """

    code: str
    digit_words: dict[str, str]
    compositional_number_words: frozenset[str]
    filler_re: Pattern[str]
    abbreviations: dict[str, str]
    symbol_map: list[tuple[str, str]]
    email_lexicon: dict[str, str]
    url_lexicon: dict[str, str]
    currency_symbols: dict[str, tuple[str, str]]
    currency_plurals: dict[str, str]
    currency_symbol_trailing: bool
    currency_conjunction: str
    word_for_percent: str
    ordinal_re: Pattern[str]
    thousands_separators: str
    decimal_word: str
    spelling_variants: dict[str, str] = field(default_factory=dict)
    name_variants: dict[str, str] = field(default_factory=dict)
    colloquial_forms: dict[str, str] = field(default_factory=dict)
    hyphen_joined_prefixes: tuple[str, ...] = ()
    hyphenated_compounds: frozenset[str] = frozenset()
    open_compounds: dict[str, str] = field(default_factory=dict)


_REGISTRY: dict[str, LanguageData] = {}


def register(data: LanguageData) -> None:
    _REGISTRY[data.code] = data


def get_language_data(lang: str) -> LanguageData:
    if lang not in _REGISTRY:
        raise ValueError(f"Unsupported language: {lang!r}. Available: {sorted(_REGISTRY)}")
    return _REGISTRY[lang]


def supported_languages() -> list[str]:
    return sorted(_REGISTRY)


# Trigger registration of the bundled languages.
from . import de, en, fr  # noqa: E402, F401
