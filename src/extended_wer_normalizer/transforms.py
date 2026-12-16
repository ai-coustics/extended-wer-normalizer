"""jiwer-compatible AbstractTransform subclasses for WER normalization.

Every transform that needs language-specific data accepts `language="en"` and
reads its lexicon from `extended_wer_normalizer.languages.get_language_data`.
The English defaults preserve the package's pre-0.3 behavior bit-for-bit.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from jiwer import AbstractTransform

from .languages import get_language_data

# ---------------------------------------------------------------------------
# Number normalization
# ---------------------------------------------------------------------------


class ExpandDigitRuns(AbstractTransform):
    """Split runs of 2+ consecutive digits into space-separated single digits.

    Preserves leading zeros and handles phone-number sequences:
      "0176"  → "0 1 7 6"
      "5589"  → "5 5 8 9"
      "5.99"  → unchanged  (decimal part after "." is not split)

    Language-agnostic.
    """

    def process_string(self, s: str) -> str:
        # (?<![.,\d]) skips digit runs preceded by "." or "," (decimal separators
        # in either English or continental notation) or another digit.
        return re.sub(r"(?<![.,\d])\d{2,}", lambda m: " ".join(m.group()), s)


_LETTER_DIGIT_BOUNDARY_RE = re.compile(r"(?<=[^\W\d_])(?=\d)|(?<=\d)(?=[^\W\d_])")


class SplitLetterDigitBoundaries(AbstractTransform):
    """Put a space between letters and digits: "user123" → "user 123".

    Without it, ExpandDigitRuns splits only the digits and leaves the first
    one attached ("user1 2 3"), and "4g" never matches spoken "four g".
    Language-agnostic.
    """

    def process_string(self, s: str) -> str:
        return _LETTER_DIGIT_BOUNDARY_RE.sub(" ", s)


class CompoundSpokenNumbersToDigits(AbstractTransform):
    """Convert runs of spoken-number words to their digit form.

    Examples:
      en: "twenty one"               → "21"
      en: "one hundred twenty three" → "123"
      en: "one thousand"             → "1000"
      de: "einundzwanzig"            → "21"
      de: "einhundertdreiundzwanzig" → "123"
      de: "vierundneunzig"           → "94"
      fr: "vingt et un"              → "21"
      fr: "quatre-vingt-quatorze"    → "94"
      fr: "cent vingt-trois"         → "123"

    Built on top of `text2num.alpha2digit`, which handles language-specific
    compound-number grammar (English "tens-then-units", German
    "<units>und<tens>", French "quatre-vingt" multiplication, etc.). Isolated
    single-digit words like "one" / "ein" / "un" are deliberately left alone
    by `alpha2digit` — they continue through the pipeline to be handled by
    `DigitWordsToChars` (which preserves punctuation) and then by
    `ExpandDigitRuns`. Phone-digit-style readings like "zero one seven six"
    or "ein zwei drei" turn into "01 7 6" / "1 2 3" here, but
    `ExpandDigitRuns` then splits the leading "01" pair into "0 1", which
    matches the canonical form produced for the digit string "0176".

    No-op for languages not supported by `text2num` (currently any code
    outside {en, fr, de, es, pt, nl, it}). `LanguageData.code` is what
    determines the routing.
    """

    # text2num as of 3.x — extend this set if/when new languages land upstream.
    _SUPPORTED: frozenset[str] = frozenset({"en", "fr", "de", "es", "pt", "nl", "it"})

    def __init__(self, language: str = "en") -> None:
        # Resolve via the language registry so a typo in `language` raises early.
        self._code = get_language_data(language).code
        self._enabled = self._code in self._SUPPORTED

    def process_string(self, s: str) -> str:
        if not self._enabled or not s:
            return s
        from text_to_num import alpha2digit

        return alpha2digit(s, self._code)


class DigitWordsToChars(AbstractTransform):
    """Convert isolated single-digit words to digit characters.

    Leaves digit words adjacent to compositional number words (twenty, hundred…)
    unchanged to avoid producing inconsistent mixed forms like "twenty 1".
    """

    def __init__(self, language: str = "en") -> None:
        data = get_language_data(language)
        self._digit_words = data.digit_words
        self._compositional = data.compositional_number_words

    def process_string(self, s: str) -> str:
        words = s.split()
        out: list[str] = []
        for i, word in enumerate(words):
            bare = word.lower().rstrip(".,!?;:")
            if bare in self._digit_words:
                left = words[i - 1].lower().rstrip(".,!?;:") if i > 0 else ""
                right = words[i + 1].lower().rstrip(".,!?;:") if i < len(words) - 1 else ""
                if left in self._compositional or right in self._compositional:
                    out.append(word)
                else:
                    punct = word[len(word.rstrip(".,!?;:")) :]
                    out.append(self._digit_words[bare] + punct)
            else:
                out.append(word)
        return " ".join(out)


# ---------------------------------------------------------------------------
# Email normalization
# ---------------------------------------------------------------------------

_EMAIL_RE = re.compile(
    r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}",
)


class NormalizeEmails(AbstractTransform):
    """Convert email addresses to spoken-word form.

    English example: user.name+tag@sub.example.com
      → "user dot name plus tag at sub dot example dot com"
    """

    def __init__(self, language: str = "en") -> None:
        self._lex = get_language_data(language).email_lexicon

    def _expand(self, part: str) -> str:
        part = re.sub(r"\.", f" {self._lex['dot']} ", part)
        part = re.sub(r"-", f" {self._lex['dash']} ", part)
        part = re.sub(r"\+", f" {self._lex['plus']} ", part)
        part = re.sub(r"_", f" {self._lex['underscore']} ", part)
        return part

    def process_string(self, s: str) -> str:
        def _sub(match: re.Match[str]) -> str:
            email = match.group()
            local, domain = email.split("@", 1)
            return f"{self._expand(local)} {self._lex['at']} {self._expand(domain)}"

        return _EMAIL_RE.sub(_sub, s)


# ---------------------------------------------------------------------------
# URL normalization
# ---------------------------------------------------------------------------

_URL_RE = re.compile(
    r"https?://(?:www\.)?([A-Za-z0-9.\-]+)(?:/[^\s]*)?",
)


class NormalizeURLs(AbstractTransform):
    """Convert URLs to their spoken domain form, dropping scheme and path.

    English example: "https://www.example-site.com/some/path?q=1" → "example dash site dot com"
    """

    def __init__(self, language: str = "en") -> None:
        self._lex = get_language_data(language).url_lexicon

    def process_string(self, s: str) -> str:
        def _sub(match: re.Match[str]) -> str:
            domain = match.group(1)
            domain = re.sub(r"\.", f" {self._lex['dot']} ", domain)
            domain = re.sub(r"-", f" {self._lex['dash']} ", domain)
            return domain.strip()

        return _URL_RE.sub(_sub, s)


# ---------------------------------------------------------------------------
# Filler words & stutter/repetition
# ---------------------------------------------------------------------------

_MULTI_SPACE_RE = re.compile(r" {2,}")


class RemoveFillerWords(AbstractTransform):
    """Remove spoken filler words (language-specific patterns).

    Common in spontaneous speech and often transcribed by ASR models.
    """

    def __init__(self, language: str = "en") -> None:
        self._filler_re = get_language_data(language).filler_re

    def process_string(self, s: str) -> str:
        s = self._filler_re.sub("", s)
        return _MULTI_SPACE_RE.sub(" ", s).strip()


class CollapseRepetitions(AbstractTransform):
    """Collapse long runs of the same consecutive word to a single occurrence.

    Models ASR hallucination loops: "yes yes yes yes" → "yes". Only runs with
    more than ``max_repeats`` repetitions are collapsed, so ordinary doublings
    ("no no") and short repeats are preserved. With the default ``max_repeats=3``
    a word must appear at least 4 times in a row before collapsing.

    All-digit tokens are exempt: ``ExpandDigitRuns`` runs earlier in the
    pipeline and turns round numbers into repeated digits ("ten thousand" →
    "10000" → "1 0 0 0 0"), and phone numbers legitimately repeat digits —
    collapsing either destroys the value ("1 0 0 0 0" → "1 0").

    Case-insensitive comparison; preserves the first occurrence's casing.
    Language-agnostic.
    """

    def __init__(self, max_repeats: int = 3) -> None:
        if max_repeats < 1:
            raise ValueError("max_repeats must be >= 1")
        self._max_repeats = max_repeats

    def process_string(self, s: str) -> str:
        words = s.split()
        if not words:
            return s
        out: list[str] = []
        i = 0
        n = len(words)
        while i < n:
            j = i + 1
            while j < n and words[j].lower() == words[i].lower():
                j += 1
            # Repetitions beyond the first occurrence in this run.
            if (j - i) - 1 >= self._max_repeats and not words[i].isdigit():
                out.append(words[i])
            else:
                out.extend(words[i:j])
            i = j
        return " ".join(out)


# ---------------------------------------------------------------------------
# Abbreviation expansion
# ---------------------------------------------------------------------------


class ExpandAbbreviations(AbstractTransform):
    """Expand common spoken abbreviations to their full form.

    English examples: "Dr. Smith" → "doctor Smith", "vs." → "versus"
    """

    def __init__(self, language: str = "en") -> None:
        data = get_language_data(language)
        self._abbreviations = data.abbreviations
        if data.abbreviations:
            self._re: re.Pattern[str] | None = re.compile(
                r"(?<!\w)(" + "|".join(re.escape(k) for k in data.abbreviations) + r")",
                re.IGNORECASE,
            )
        else:
            self._re = None

    def process_string(self, s: str) -> str:
        if self._re is None:
            return s
        return self._re.sub(lambda m: self._abbreviations[m.group().lower()], s)


# ---------------------------------------------------------------------------
# Symbol normalization
# ---------------------------------------------------------------------------


class NormalizeSymbols(AbstractTransform):
    """Replace common written symbols with their spoken equivalents.

    Only replaces symbols that appear as standalone tokens (surrounded by spaces
    or text boundaries) to avoid corrupting emails and URLs.
    """

    def __init__(self, language: str = "en") -> None:
        self._symbol_map = get_language_data(language).symbol_map

    def process_string(self, s: str) -> str:
        for symbol, word in self._symbol_map:
            s = s.replace(symbol, word)
        return s


# ---------------------------------------------------------------------------
# Number formats
# ---------------------------------------------------------------------------


class RemoveThousandsSeparators(AbstractTransform):
    """Drop the language's digit-grouping separator from written numbers.

    Runs before currency/percent verbalization so "$12,500" is read as one
    amount rather than 12 dollars 50 cents. Only strict groups of exactly
    three digits are joined, so separator chains that aren't grouped numbers
    (IPs, versions, dates) pass through untouched.

    en: "12,500" → "12500"    de: "12.500" → "12500"    fr: "12 500" → "12500"
    """

    def __init__(self, language: str = "en") -> None:
        sep = "[" + re.escape(get_language_data(language).thousands_separators) + "]"
        self._re = re.compile(rf"(?<![\d.,])\d{{1,3}}(?:{sep}\d{{3}})+(?!\d|{sep}\d)")
        self._sep = re.compile(sep)

    def process_string(self, s: str) -> str:
        return self._re.sub(lambda m: self._sep.sub("", m.group()), s)


# A single separator between digits; chains like "1.2.3", "192.168.0.1",
# "1.1.2024" or "1,2,3" are left alone.
_DECIMAL_RE = re.compile(r"(?<![\d.,])(\d+)[.,](\d+)(?![.,]?\d)")
# A bare leading separator: ".5" (spoken "point five").
_LEADING_DECIMAL_RE = re.compile(r"(?<![\w.,])[.,](\d)")


class NormalizeDecimals(AbstractTransform):
    """Spell out the decimal separator so "3.5" and "35" stay distinct.

    Runs after `CompoundSpokenNumbersToDigits`, which turns "three point five"
    into "3.5", and before punctuation removal, which would otherwise delete
    the separator. Either "." or "," is accepted in every language, as in
    currency and percent parsing; thousands separators are already gone.

    en: "3.5" → "3 point 5"    de: "3,5" → "3 komma 5"    fr: "3,5" → "3 virgule 5"
    en: ".5"  → "point 5"
    """

    def __init__(self, language: str = "en") -> None:
        self._word = get_language_data(language).decimal_word

    def process_string(self, s: str) -> str:
        s = _DECIMAL_RE.sub(rf"\1 {self._word} \2", s)
        return _LEADING_DECIMAL_RE.sub(rf"{self._word} \1", s)


# ---------------------------------------------------------------------------
# Number verbalization
# ---------------------------------------------------------------------------


def _num2words(n: int, language: str, **kwargs: str) -> str:
    """``num2words`` with hyphens split and group commas dropped.

    English output separates groups with commas ("twelve thousand, five
    hundred"), which ``CompoundSpokenNumbersToDigits`` would read as two
    numbers ("12000, 500") while the spoken form yields one ("12500").
    """
    from num2words import num2words

    return num2words(n, lang=language, **kwargs).replace("-", " ").replace(",", "")


def _decimal_words(whole: int, fraction: str, language: str) -> str:
    """Spell a decimal digit by digit after the point: "5", "990" → "five point
    nine nine zero".

    Going through a float (as ``num2words`` does) would drop trailing zeros
    ("5.990" → "five point nine nine"), while the spoken form keeps them.
    """
    digits = " ".join(_num2words(int(d), language) for d in fraction)
    point = get_language_data(language).decimal_word
    return f"{_num2words(whole, language)} {point} {digits}"


# ---------------------------------------------------------------------------
# Currency normalization
# ---------------------------------------------------------------------------

# Accept either "." or "," as decimal separator so German "5,99 €" and
# English "$5.99" both parse. The symbol comes either before the amount
# ("$5.99", "€20") or after it ("20 €", the German and French convention);
# thousands separators are already removed by `RemoveThousandsSeparators`.
_CURRENCY_SYMBOLS = "[$€£¥₹]"
_AMOUNT = r"(?P<major>\d+)(?:[.,](?P<minor>\d+))?"
_PREFIX_CURRENCY_RE = re.compile(rf"(?P<symbol>{_CURRENCY_SYMBOLS})\s*{_AMOUNT}")
_SUFFIX_CURRENCY_RE = re.compile(rf"(?<![\d.,]){_AMOUNT}\s*(?P<symbol>{_CURRENCY_SYMBOLS})")
_BARE_CURRENCY_RE = re.compile(_CURRENCY_SYMBOLS)


def _pluralize(unit: str, count: int, plurals: dict[str, str]) -> str:
    if count == 1:
        return unit
    return plurals.get(unit, unit + "s")


class NormalizeCurrency(AbstractTransform):
    """Convert currency amounts to spoken form.

    English examples:
      "$5"    → "five dollars"
      "$5.99" → "five dollars ninety nine cents"
      "€3.50" → "three euros fifty cents"
      "$5.999" → "five point nine nine nine dollars"

    German: "5,99 €" → "fünf euro neunundneunzig cent"

    A symbol without an amount becomes its plural unit name ("in €" →
    "in euro"), so it matches the spoken word instead of surviving
    punctuation removal as a stray "€".
    """

    def __init__(self, language: str = "en") -> None:
        data = get_language_data(language)
        self._language = language
        self._symbols = data.currency_symbols
        self._plurals = data.currency_plurals
        # The language's own convention goes first ("5 € 20" is 5 euros in German).
        self._patterns = (_PREFIX_CURRENCY_RE, _SUFFIX_CURRENCY_RE)
        if data.currency_symbol_trailing:
            self._patterns = self._patterns[::-1]

    def process_string(self, s: str) -> str:
        def n2w(n: int) -> str:
            return _num2words(n, self._language)

        def _sub(match: re.Match[str]) -> str:
            symbol = match["symbol"]
            major = int(match["major"])
            minor_str = match["minor"]
            unit_major, unit_minor = self._unit(symbol)

            if minor_str and len(minor_str) > 2:
                # Not a cents amount ("$5.999"): read it as a decimal number,
                # "five point nine nine nine dollars".
                amount = _decimal_words(major, minor_str, self._language)
                return f"{amount} {_pluralize(unit_major, 2, self._plurals)}"

            minor = int(minor_str.ljust(2, "0")) if minor_str else 0
            parts = []
            # "$0.50" is spoken "fifty cents", not "zero dollars fifty cents".
            if major > 0 or not (minor and unit_minor):
                parts.append(f"{n2w(major)} {_pluralize(unit_major, major, self._plurals)}")
            if minor > 0 and unit_minor:
                parts.append(f"{n2w(minor)} {_pluralize(unit_minor, minor, self._plurals)}")
            return " ".join(parts)

        def _bare(match: re.Match[str]) -> str:
            unit_major = self._unit(match.group())[0]
            return f" {_pluralize(unit_major, 2, self._plurals)} "

        for pattern in self._patterns:
            s = pattern.sub(_sub, s)
        return _BARE_CURRENCY_RE.sub(_bare, s)

    def _unit(self, symbol: str) -> tuple[str, str]:
        return self._symbols.get(symbol, ("dollar", "cent"))


class DropCurrencyConjunction(AbstractTransform):
    """Remove the spoken "and" between a major and a minor currency amount.

    Runs after `CompoundSpokenNumbersToDigits`, so the amount is one token:
    "5 dollars and 99 cents" → "5 dollars 99 cents", matching what
    `NormalizeCurrency` produces for "$5.99". German "und" and French "et"
    likewise.
    """

    def __init__(self, language: str = "en") -> None:
        data = get_language_data(language)
        majors = {major for major, _ in data.currency_symbols.values()}
        minors = {minor for _, minor in data.currency_symbols.values() if minor}

        def units(names: set[str]) -> set[str]:
            return names | {data.currency_plurals.get(n, n) for n in names}

        def alternation(forms: set[str]) -> str:
            # Longest first, so "dollars" wins over "dollar".
            ordered = sorted(forms, key=lambda form: -len(form))
            return "|".join(map(re.escape, ordered))

        # The amount is one token: digits from `CompoundSpokenNumbersToDigits`,
        # or a single digit word it leaves alone ("one cent").
        amount = rf"\d+|{alternation(set(data.digit_words))}"
        self._re = re.compile(
            rf"\b({alternation(units(majors))})\s+{re.escape(data.currency_conjunction)}"
            rf"\s+((?:{amount})\s+(?:{alternation(units(minors))}))\b",
            re.IGNORECASE,
        )

    def process_string(self, s: str) -> str:
        return self._re.sub(r"\1 \2", s)


# ---------------------------------------------------------------------------
# Percentage normalization
# ---------------------------------------------------------------------------

# Accept either "." or "," as decimal separator (French uses comma).
_PERCENT_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*%")


class NormalizePercentages(AbstractTransform):
    """Convert percentage notation to spoken form.

    English examples: "50%" → "fifty percent", "3.5%" → "three point five percent"
    French: "3,5%" → "trois virgule cinq pour cent"
    """

    def __init__(self, language: str = "en") -> None:
        self._language = language
        self._word = get_language_data(language).word_for_percent

    def process_string(self, s: str) -> str:
        def _replace(m: re.Match[str]) -> str:
            whole, _, fraction = m.group(1).replace(",", ".").partition(".")
            if fraction:
                spoken = _decimal_words(int(whole), fraction, self._language)
            else:
                spoken = _num2words(int(whole), self._language)
            return f"{spoken} {self._word}"

        return _PERCENT_RE.sub(_replace, s)


# ---------------------------------------------------------------------------
# Ordinal normalization
# ---------------------------------------------------------------------------


class NormalizeOrdinals(AbstractTransform):
    """Convert ordinal numerals to spoken word form.

    English: "1st" → "first", "15th" → "fifteenth"
    German:  "1. Januar" → "erste januar"
    French:  "1er" → "premier", "2e" → "deuxième"
    """

    def __init__(self, language: str = "en") -> None:
        self._language = language
        self._re = get_language_data(language).ordinal_re

    def process_string(self, s: str) -> str:
        def _replace(m: re.Match[str]) -> str:
            return _num2words(int(m.group(1)), self._language, to="ordinal")

        return self._re.sub(_replace, s)


# ---------------------------------------------------------------------------
# Hyphenated compounds
# ---------------------------------------------------------------------------

_INTRA_WORD_HYPHEN_RE = re.compile(r"(?<=\w)-(?=\w)")


class SplitHyphenatedWords(AbstractTransform):
    """Split intra-word hyphens into spaces: "fixed-term" → "fixed term".

    jiwer's `RemovePunctuation` deletes "-" without inserting a space, joining
    hyphenated compounds into one token ("fixed-term" → "fixedterm"). A
    hypothesis writing the same compound with a space then scores as
    substitution + insertion although the words are identical. Splitting first
    makes both spellings normalize to the same tokens.

    Only hyphens between word characters are split; boundary hyphens
    ("-dangling", "trailing -") are left for `RemovePunctuation` to drop.
    Must run after `CompoundSpokenNumbersToDigits`, which needs hyphens intact
    to parse hyphenated number words ("twenty-one", "quatre-vingt-quatorze"),
    and before `RemovePunctuation`.

    Language-agnostic.
    """

    def process_string(self, s: str) -> str:
        return _INTRA_WORD_HYPHEN_RE.sub(" ", s)


def _alternation(words: Iterable[str]) -> str:
    # Longest first, so a word is never cut short by a shorter alternative.
    return "|".join(re.escape(w) for w in sorted(words, key=lambda w: -len(w)))


class JoinHyphenatedCompounds(AbstractTransform):
    """Write compounds spelled closed or hyphenated closed: "e-mail" → "email".

    Drops the hyphen after a prefix in `LanguageData.hyphen_joined_prefixes`
    when at least two letters and no digit follow it ("co-worker" →
    "coworker", but "E-L-L-A" and "E-4" stay), and in each compound of
    `LanguageData.hyphenated_compounds`, optionally plural ("set-ups" →
    "setups"). Their open forms are left alone. English data and inclusion
    rules: `en_compound_spellings`.

    Must run before `SplitHyphenatedWords`, which would otherwise turn the
    hyphen into a space. No-op for languages without the tables.
    """

    def __init__(self, language: str = "en") -> None:
        data = get_language_data(language)
        patterns = []
        if data.hyphen_joined_prefixes:
            patterns.append(
                rf"(?<![\w-])(?:{_alternation(data.hyphen_joined_prefixes)})-"
                r"(?=[^\W\d_]{2,}(?![\w]))"
            )
        if data.hyphenated_compounds:
            patterns.append(rf"(?<![\w-])(?:{_alternation(data.hyphenated_compounds)})s?(?![\w-])")
        self._re = re.compile("|".join(patterns), re.IGNORECASE) if patterns else None

    def process_string(self, s: str) -> str:
        if self._re is None:
            return s
        return self._re.sub(lambda m: m.group(0).replace("-", ""), s)


class JoinOpenCompounds(AbstractTransform):
    """Join compounds also written open: "back seat" → "backseat".

    Uses `LanguageData.open_compounds`, open spelling → closed spelling,
    matched as whole words with an optional "s", "ed" or "ing" ("short
    listed" → "shortlisted"). Runs after `SplitHyphenatedWords`, so
    "back-seat" is covered too. English data and inclusion rule:
    `en_compound_spellings`.

    Must run after `ToLowerCase` and `RemovePunctuation` (keys are lowercase
    words separated by one space). No-op for languages without the table.
    """

    def __init__(self, language: str = "en") -> None:
        self._compounds = get_language_data(language).open_compounds
        self._re = (
            re.compile(rf"(?<!\S)({_alternation(self._compounds)})(s|ed|ing)?(?!\S)")
            if self._compounds
            else None
        )

    def process_string(self, s: str) -> str:
        if self._re is None:
            return s
        return self._re.sub(lambda m: self._compounds[m.group(1)] + (m.group(2) or ""), s)


# ---------------------------------------------------------------------------
# Typographic apostrophes
# ---------------------------------------------------------------------------

# A typographic apostrophe (’ U+2019, ʼ U+02BC, or a misused ‘ U+2018) between
# two word characters. Quote marks at a word edge ("‘sorry’") are left alone.
_TYPOGRAPHIC_APOSTROPHE_RE = re.compile(r"(?<=\w)[’ʼ‘](?=\w)")


class NormalizeApostrophes(AbstractTransform):
    """Replace typographic apostrophes inside words with ASCII: he’s → he's.

    jiwer.ExpandCommonEnglishContractions only matches the ASCII apostrophe;
    without this step "he’s" loses its apostrophe in punctuation removal and
    becomes "hes", while "he's" becomes "he is". Must run before the
    contraction step.
    """

    def process_string(self, s: str) -> str:
        return _TYPOGRAPHIC_APOSTROPHE_RE.sub("'", s)


# ---------------------------------------------------------------------------
# French elision contractions
# ---------------------------------------------------------------------------

# Matches the common French elision prefixes followed by an apostrophe
# (ASCII or typographic). Maps "j'aime" → "j aime", mirroring what
# jiwer.ExpandCommonEnglishContractions does for English contractions.
_FR_ELISIONS_RE = re.compile(
    r"\b(l|d|n|s|m|t|j|c|qu|jusqu|lorsqu|puisqu|quoiqu)['’]",
    re.IGNORECASE,
)


class ExpandFrenchElisions(AbstractTransform):
    """Expand French elision contractions: j'aime → j aime, l'eau → l eau.

    The contracted prefix is split off the following word with a space so that
    ASR output (which often expands or omits the apostrophe) aligns with the
    reference. Matches both ASCII (') and typographic (’) apostrophes.
    """

    def process_string(self, s: str) -> str:
        return _FR_ELISIONS_RE.sub(lambda m: m.group(1) + " ", s)


# ---------------------------------------------------------------------------
# Dialect spelling and name variants
# ---------------------------------------------------------------------------


class _TokenMapTransform(AbstractTransform):
    """Replace each whitespace-separated token found in `self._variants`."""

    _variants: dict[str, str]

    def process_string(self, s: str) -> str:
        if not self._variants or not s:
            return s
        get = self._variants.get
        return " ".join(get(token, token) for token in s.split())


class NormalizeSpellingVariants(_TokenMapTransform):
    """Canonicalize dialect spellings: "travelling" → "traveling".

    English maps British spellings to American ones using
    `LanguageData.spelling_variants` (adapted from Whisper's
    `EnglishSpellingNormalizer` table). Without this step, a hypothesis and
    reference that differ only in dialect spelling score one substitution per
    differing word ("colour" vs. "color") although the utterance is identical.

    Exact-match lookup over whitespace-separated tokens, so words that merely
    contain a variant as a substring are never touched. Must run after
    `ToLowerCase` (table keys are lowercase) and after `RemovePunctuation`
    (so tokens carry no attached punctuation for the split to isolate).

    German maps joined spellings to split ones ("nochmal" → "noch mal").
    No-op for languages with an empty `spelling_variants` map (currently
    everything but "en" and "de").
    """

    def __init__(self, language: str = "en") -> None:
        self._variants = get_language_data(language).spelling_variants


class NormalizeNameVariants(_TokenMapTransform):
    """Merge spellings of the same given name: "stephen" → "steven".

    Uses `LanguageData.name_variants` (English: `en_name_variants`, which
    documents the inclusion rule). Same token lookup and placement
    constraints as `NormalizeSpellingVariants`. No-op for languages with an
    empty map (currently everything but "en").
    """

    def __init__(self, language: str = "en") -> None:
        self._variants = get_language_data(language).name_variants


class NormalizeColloquialForms(_TokenMapTransform):
    """Expand spoken short forms: "hab" → "habe", "gibts" → "gibt es".

    Uses `LanguageData.colloquial_forms` (German: `de_colloquial_forms`, which
    documents the inclusion rule; English only maps "okay" → "ok"). Same
    token lookup and placement constraints as `NormalizeSpellingVariants`.
    """

    def __init__(self, language: str = "en") -> None:
        self._variants = get_language_data(language).colloquial_forms
