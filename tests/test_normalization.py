"""Unit tests for extended-wer-normalizer.

Number normalization tests ported from aicpy/tests/test_wer_normalization.py.
Additional tests cover email, URL, filler, abbreviation, currency, ordinal,
percentage, symbol, hyphen-compound, and spelling-variant normalizations.
"""

import jiwer
import pytest

from extended_wer_normalizer import normalize_for_wer
from extended_wer_normalizer.languages.de_colloquial_forms import DE_COLLOQUIAL_FORMS
from extended_wer_normalizer.languages.en_compound_spellings import (
    EN_HYPHENATED_COMPOUNDS,
    EN_OPEN_COMPOUNDS,
)
from extended_wer_normalizer.languages.en_name_variants import EN_NAME_VARIANTS
from extended_wer_normalizer.languages.en_spelling_variants import (
    _ADDITIONS,
    _UPSTREAM,
    EN_SPELLING_VARIANTS,
)
from extended_wer_normalizer.transforms import (
    CollapseRepetitions,
    DropCurrencyConjunction,
    ExpandAbbreviations,
    JoinHyphenatedCompounds,
    JoinOpenCompounds,
    NormalizeApostrophes,
    NormalizeColloquialForms,
    NormalizeCurrency,
    NormalizeDecimals,
    NormalizeEmails,
    NormalizeNameVariants,
    NormalizeOrdinals,
    NormalizePercentages,
    NormalizeSpellingVariants,
    NormalizeSymbols,
    NormalizeURLs,
    RemoveFillerWords,
    RemoveThousandsSeparators,
    SplitHyphenatedWords,
    SplitLetterDigitBoundaries,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def wer(ref: str, hyp: str) -> float:
    return jiwer.wer(
        normalize_for_wer(ref),
        normalize_for_wer(hyp),
    )


# ===========================================================================
# NUMBER NORMALIZATION (ported from aicpy)
# ===========================================================================


@pytest.mark.parametrize(
    "a, b",
    [
        ("0176", "0 1 7 6"),
        ("0176", "zero one seven six"),
        ("0 1 7 6", "zero one seven six"),
        ("One Two Three Four Five", "1 2 3 4 5"),
        ("One. One. Two. Three.", "one one two three"),
        ("No. Yes. No. No. Yes.", "no yes no no yes"),
        ("0178 One. Two. Three.", "zero one seven eight one two three"),
        ("0178 One. Two. Three.", "0 1 7 8 1 2 3"),
        ("Please press 1 2 3 and confirm.", "please press one two three and confirm"),
        ("0 One 2 Three 4", "zero one two three four"),
        # Compound spoken numbers must collapse to the same digit form as the
        # numeric representation (both end up split into space-separated digits
        # by ExpandDigitRuns).
        ("twenty one", "21"),
        ("thirty five", "35"),
        ("one hundred twenty three", "123"),
        ("two hundred twenty one", "221"),
        ("one thousand", "1000"),
        # Compound numbers embedded in sentences.
        ("I have twenty one apples", "I have 21 apples"),
        ("call extension thirty five please", "call extension 35 please"),
    ],
)
def test_number_normalization_produces_equal_strings(a, b):
    assert normalize_for_wer(a) == normalize_for_wer(b), (
        f"\n  normalize_for_wer({a!r}) → {normalize_for_wer(a)!r}"
        f"\n  normalize_for_wer({b!r}) → {normalize_for_wer(b)!r}"
    )


@pytest.mark.parametrize(
    "a, b",
    [
        # German compound numbers — single-word "<units>und<tens>".
        ("einundzwanzig", "21"),
        ("fünfunddreißig", "35"),
        ("einhundertdreiundzwanzig", "123"),
        ("zweihunderteinundzwanzig", "221"),
        ("eintausend", "1000"),
        ("vierundneunzig", "94"),
        ("zwölf", "12"),
        # Embedded in sentences.
        ("ich habe einundzwanzig Äpfel", "ich habe 21 Äpfel"),
    ],
)
def test_number_normalization_de_compound_equal_strings(a, b):
    assert normalize_for_wer(a, language="de") == normalize_for_wer(b, language="de"), (
        f"\n  normalize_for_wer({a!r}, 'de') → {normalize_for_wer(a, language='de')!r}"
        f"\n  normalize_for_wer({b!r}, 'de') → {normalize_for_wer(b, language='de')!r}"
    )


@pytest.mark.parametrize(
    "a, b",
    [
        # French compound numbers — `et`-joined, hyphenated, `quatre-vingt` multiplicative.
        ("vingt et un", "21"),
        ("vingt-et-un", "21"),
        ("trente-cinq", "35"),
        ("cent vingt-trois", "123"),
        ("deux cent vingt et un", "221"),
        ("mille", "1000"),
        ("quatre-vingt-quatorze", "94"),
        ("quatre-vingts", "80"),
        ("soixante-dix", "70"),
        ("douze", "12"),
        # Embedded in sentences.
        ("j'ai vingt et un ans", "j'ai 21 ans"),
    ],
)
def test_number_normalization_fr_compound_equal_strings(a, b):
    assert normalize_for_wer(a, language="fr") == normalize_for_wer(b, language="fr"), (
        f"\n  normalize_for_wer({a!r}, 'fr') → {normalize_for_wer(a, language='fr')!r}"
        f"\n  normalize_for_wer({b!r}, 'fr') → {normalize_for_wer(b, language='fr')!r}"
    )


@pytest.mark.parametrize(
    "ref, hyp",
    [
        (
            "0176. 4151. 5589",
            "zero one seven six four one five one five five eight nine",
        ),
        ("0176. 4151. 5589", "0 1 7 6 4 1 5 1 5 5 8 9"),
        ("01715589", "zero one seven one five five eight nine"),
        ("1 2 3 4 5", "One Two Three Four Five"),
        ("One Two Three Four Five", "1 2 3 4 5"),
        ("No. Yes. No. No. Yes.", "no yes no no yes"),
        ("No. Yes. No. No. Yes.", "No Yes No No Yes"),
        (
            "One. One. Two. Three. Four. Five."
            " Six. Six. Five. Four. Three. Two. One."
            " Yes. Yes. No.",
            "one one two three four five six six five four three two one yes yes no",
        ),
        (
            "One. One. Two. Three. Four. Five."
            " Six. Six. Five. Four. Three. Two. One."
            " Yes. Yes. No.",
            "1 1 2 3 4 5 6 6 5 4 3 2 1 yes yes no",
        ),
        ("0178 One. Two. Three.", "zero one seven eight one two three"),
        ("Zero One Seven Eight 1 2 3", "zero one seven eight one two three"),
        ("Please press 1 2 3 and confirm.", "please press one two three and confirm"),
        ("0 One 2 Three 4", "zero one two three four"),
        (
            "0176 4151 5589 Yes. No. Yes.",
            "zero one seven six four one five one five five eight nine yes no yes",
        ),
        ("0178 One. Two. Three. Yes.", "0 1 7 8 1 2 3 yes"),
    ],
)
def test_equivalent_number_formats_have_zero_wer(ref, hyp):
    assert wer(ref, hyp) == 0.0, (
        f"\nWER={wer(ref, hyp):.4f} (expected 0.0)"
        f"\n  ref: {ref!r} → {normalize_for_wer(ref)!r}"
        f"\n  hyp: {hyp!r} → {normalize_for_wer(hyp)!r}"
    )


@pytest.mark.parametrize(
    "ref, hyp, description",
    [
        ("one two three", "one two four", "last digit wrong"),
        ("one two three four", "one two three", "missing last digit"),
        ("one two three", "one two three four", "extra digit at end"),
        ("one two three", "four five six", "all digits wrong"),
        (
            "0176 4151 5589",
            "zero one seven six four one five two five five eight nine",
            "one digit swapped",
        ),
        (
            "0178 One. Two. Three.",
            "zero one seven eight one two four",
            "last word-digit wrong",
        ),
        (
            "0178 One. Two. Three.",
            "zero one seven nine one two three",
            "one digit in block wrong",
        ),
    ],
)
def test_actual_errors_have_nonzero_wer(ref, hyp, description):
    score = wer(ref, hyp)
    assert score > 0.0, f"[{description}] Expected WER > 0 but got {score}"


@pytest.mark.parametrize(
    "text",
    [
        "0176. 4151. 5589",
        "zero one seven six four one five one five five eight nine",
        "One Two Three Four Five",
        "No. Yes. No. No. Yes.",
        "in language infinitely many words can be written with a small set of letters",
    ],
)
def test_number_normalization_is_idempotent(text):
    once = normalize_for_wer(text)
    twice = normalize_for_wer(once)
    assert once == twice, f"Not idempotent:\n  once:  {once!r}\n  twice: {twice!r}"


# ===========================================================================
# EMAIL NORMALIZATION
# ===========================================================================


@pytest.mark.parametrize(
    "input_text, expected_fragment",
    [
        ("user@example.com", "user at example dot com"),
        ("info@ai-coustics.com", "info at ai dash coustics dot com"),
        ("first.last@sub.domain.org", "first dot last at sub dot domain dot org"),
        ("user+tag@example.com", "user plus tag at example dot com"),
    ],
)
def test_email_normalization(input_text, expected_fragment):
    t = NormalizeEmails()
    result = t.process_string(input_text)
    assert expected_fragment in result, f"{input_text!r} → {result!r}"


def test_email_zero_wer():
    ref = "contact us at info at example dot com"
    hyp = "contact us at info@example.com"
    assert wer(ref, hyp) == 0.0, f"WER={wer(ref, hyp)}"


def test_email_idempotent():
    t = NormalizeEmails()
    text = "user@example.com"
    once = t.process_string(text)
    twice = t.process_string(once)
    assert once == twice


# ===========================================================================
# URL NORMALIZATION
# ===========================================================================


@pytest.mark.parametrize(
    "input_text, expected_fragment",
    [
        ("https://example.com", "example dot com"),
        ("http://www.example.com/path?q=1", "example dot com"),
        ("visit https://my-site.org/page", "visit my dash site dot org"),
    ],
)
def test_url_normalization(input_text, expected_fragment):
    t = NormalizeURLs()
    result = t.process_string(input_text)
    assert expected_fragment in result, f"{input_text!r} → {result!r}"


def test_url_zero_wer():
    ref = "visit example dot com"
    hyp = "visit https://example.com"
    assert wer(ref, hyp) == 0.0, f"WER={wer(ref, hyp)}"


# ===========================================================================
# FILLER WORD REMOVAL
# ===========================================================================


@pytest.mark.parametrize(
    "input_text, expected",
    [
        ("um hello", "hello"),
        ("uh yes please", "yes please"),
        ("hmm I think so", "I think so"),
        ("well um uh you know", "well you know"),
        ("mhm sure", "sure"),
    ],
)
def test_filler_removal(input_text, expected):
    t = RemoveFillerWords()
    result = t.process_string(input_text)
    assert result.strip() == expected, f"{input_text!r} → {result!r}"


def test_filler_zero_wer():
    ref = "yes please"
    hyp = "um yes uh please"
    assert wer(ref, hyp) == 0.0, f"WER={wer(ref, hyp)}"


# ===========================================================================
# STUTTER / REPETITION COLLAPSE
# ===========================================================================


@pytest.mark.parametrize(
    "input_text, expected",
    [
        # Default max_repeats=3 → collapse only runs of 4+ occurrences.
        ("I I I I think", "I think"),
        ("yes yes yes yes", "yes"),
        ("the the cat", "the the cat"),  # 2 occurrences — kept
        ("yes yes yes", "yes yes yes"),  # 3 occurrences — kept
        ("no no", "no no"),  # ordinary doubling — kept
        ("hello world", "hello world"),  # no repetition — unchanged
        # Digit tokens are exempt, however long the run: ExpandDigitRuns
        # produces them from round numbers, and phone numbers repeat digits.
        ("1 0 0 0 0", "1 0 0 0 0"),
        ("5 5 5 5 5", "5 5 5 5 5"),
    ],
)
def test_collapse_repetitions(input_text, expected):
    t = CollapseRepetitions()
    assert t.process_string(input_text) == expected


@pytest.mark.parametrize(
    "input_text, expected",
    [
        # Round spoken numbers survive end-to-end: 10000 expands to five
        # digits whose zero run must not read as a hallucination loop.
        ("ten thousand", "1 0 0 0 0"),
        ("twenty thousand miles", "2 0 0 0 0 miles"),
        ("an oil change at ten thousand miles", "an oil change at 1 0 0 0 0 miles"),
        # Written digits take the same path.
        ("call 5555", "call 5 5 5 5"),
    ],
)
def test_digit_runs_survive_repetition_collapse(input_text, expected):
    from extended_wer_normalizer import normalize_for_wer

    assert normalize_for_wer(input_text, language="en") == expected


def test_collapse_repetitions_custom_threshold():
    t = CollapseRepetitions(max_repeats=1)  # collapse any 2+ run
    assert t.process_string("no no") == "no"
    assert t.process_string("yes yes yes") == "yes"


def test_collapse_repetitions_rejects_zero_threshold():
    with pytest.raises(ValueError):
        CollapseRepetitions(max_repeats=0)


def test_normalize_for_wer_max_repeats_param():
    from extended_wer_normalizer import normalize_for_wer

    # Default threshold leaves a short repeat alone.
    assert normalize_for_wer("no no") == "no no"
    # Lowering the threshold via the public API collapses it.
    assert normalize_for_wer("no no", max_repeats=1) == "no"
    # Also honored on the language-agnostic fallback path.
    assert normalize_for_wer("no no", "es", max_repeats=1) == "no"


def test_stutter_zero_wer():
    ref = "I think so"
    hyp = "I I I I think so"
    assert wer(ref, hyp) == 0.0, f"WER={wer(ref, hyp)}"


# ===========================================================================
# ABBREVIATION EXPANSION
# ===========================================================================


@pytest.mark.parametrize(
    "input_text, expected_fragment",
    [
        ("Dr. Smith", "doctor Smith"),
        ("Mr. Jones", "mister Jones"),
        ("Mrs. Brown", "missus Brown"),
        ("vs. the other team", "versus the other team"),
        ("etc.", "et cetera"),
        ("approx. five", "approximately five"),
    ],
)
def test_abbreviation_expansion(input_text, expected_fragment):
    t = ExpandAbbreviations()
    result = t.process_string(input_text)
    assert expected_fragment in result, f"{input_text!r} → {result!r}"


def test_abbreviation_zero_wer():
    ref = "doctor smith"
    hyp = "Dr. Smith"
    assert wer(ref, hyp) == 0.0, f"WER={wer(ref, hyp)}"


# ===========================================================================
# CURRENCY NORMALIZATION
# ===========================================================================


@pytest.mark.parametrize(
    "input_text, expected_fragment",
    [
        ("$5", "five dollars"),
        ("$5.99", "five dollars ninety nine cents"),
        ("$1", "one dollar"),
        ("€3", "three euros"),
        ("£10.50", "ten pounds fifty pence"),
    ],
)
def test_currency_normalization(input_text, expected_fragment):
    t = NormalizeCurrency()
    result = t.process_string(input_text)
    assert expected_fragment in result, f"{input_text!r} → {result!r}"


def test_currency_zero_wer():
    ref = "it costs five dollars ninety nine cents"
    hyp = "it costs $5.99"
    assert wer(ref, hyp) == 0.0, f"WER={wer(ref, hyp)}"


@pytest.mark.parametrize(
    "language, written, spoken",
    [
        # Symbol after the amount, the German/French convention (ML-1801).
        ("de", "20 €", "zwanzig euro"),
        ("de", "5,99 €", "fünf euro neunundneunzig cent"),
        ("de", "12.500,50 €", "zwölftausendfünfhundert euro fünfzig cent"),
        ("fr", "20 €", "vingt euros"),
        ("fr", "5,99 €", "cinq euros quatre-vingt-dix-neuf centimes"),
        ("fr", "12 500 €", "douze mille cinq cents euros"),
        ("en", "10 £", "ten pounds"),
        # A symbol between two numbers follows the language's convention.
        ("de", "5 € 20 Stück", "fünf euro zwanzig stück"),
        ("en", "item 3 $5", "item three five dollars"),
        # A symbol without an amount becomes the unit name.
        ("de", "alles in €", "alles in euro"),
        ("en", "prices in $", "prices in dollars"),
    ],
)
def test_currency_symbol_position_converges(language, written, spoken):
    assert normalize_for_wer(written, language) == normalize_for_wer(spoken, language), (
        f"\n  {written!r} → {normalize_for_wer(written, language)!r}"
        f"\n  {spoken!r} → {normalize_for_wer(spoken, language)!r}"
    )


@pytest.mark.parametrize(
    "language, written, spoken",
    [
        ("en", "$5.99", "five dollars and ninety nine cents"),
        ("en", "$1.01", "one dollar and one cent"),
        ("en", "£12.50", "twelve pounds and fifty pence"),
        ("de", "5,99 €", "fünf Euro und neunundneunzig Cent"),
        ("fr", "5,99 €", "cinq euros et quatre-vingt-dix-neuf centimes"),
        ("fr", "1,01 €", "un euro et un centime"),
    ],
)
def test_spoken_currency_conjunction_converges(language, written, spoken):
    assert normalize_for_wer(written, language) == normalize_for_wer(spoken, language), (
        f"\n  {written!r} → {normalize_for_wer(written, language)!r}"
        f"\n  {spoken!r} → {normalize_for_wer(spoken, language)!r}"
    )


@pytest.mark.parametrize(
    "language, written, spoken",
    [
        ("en", "$0.50", "fifty cents"),
        ("en", "$0.01", "one cent"),
        ("en", "$0", "zero dollars"),
        ("en", "$0.00", "zero dollars"),
        ("de", "0,99 €", "neunundneunzig Cent"),
        ("fr", "0,50 €", "cinquante centimes"),
    ],
)
def test_zero_major_amount_is_not_spoken(language, written, spoken):
    assert normalize_for_wer(written, language) == normalize_for_wer(spoken, language)


@pytest.mark.parametrize(
    "language, text",
    [
        ("en", "dollars and cents"),
        ("en", "5 dollars and 3 friends"),
        ("en", "prices in dollars and rounded cents"),
        ("de", "Euro und wenige Cent"),
        ("fr", "euros et quelques centimes"),
        ("de", "Euro und Cent"),
    ],
)
def test_currency_conjunction_needs_an_amount(language, text):
    assert DropCurrencyConjunction(language).process_string(text) == text


# ===========================================================================
# PERCENTAGE NORMALIZATION
# ===========================================================================


@pytest.mark.parametrize(
    "input_text, expected",
    [
        ("50%", "fifty percent"),
        ("100%", "one hundred percent"),
        ("3%", "three percent"),
    ],
)
def test_percentage_normalization(input_text, expected):
    t = NormalizePercentages()
    result = t.process_string(input_text)
    assert expected in result, f"{input_text!r} → {result!r}"


def test_percentage_zero_wer():
    ref = "fifty percent accuracy"
    hyp = "50% accuracy"
    assert wer(ref, hyp) == 0.0, f"WER={wer(ref, hyp)}"


# English num2words separates groups with commas ("twelve thousand, five
# hundred"); left in, the verbalized amount re-digitizes as two numbers.
@pytest.mark.parametrize(
    "written, spoken",
    [
        ("$12500", "twelve thousand five hundred dollars"),
        ("$1234", "one thousand two hundred thirty four dollars"),
        ("$2500000", "two million five hundred thousand dollars"),
        ("$1234.56", "one thousand two hundred thirty four dollars fifty six cents"),
        ("12500%", "twelve thousand five hundred percent"),
        ("1234.5%", "one thousand two hundred thirty four point five percent"),
        ("1234th", "one thousand two hundred thirty fourth"),
    ],
)
def test_large_amounts_converge_with_spoken_form(written, spoken):
    assert normalize_for_wer(written) == normalize_for_wer(spoken), (
        f"\n  {written!r} → {normalize_for_wer(written)!r}"
        f"\n  {spoken!r} → {normalize_for_wer(spoken)!r}"
    )


# ===========================================================================
# NUMBER FORMATS — thousands separators and decimals
# ===========================================================================


@pytest.mark.parametrize(
    "language, written, spoken",
    [
        # Thousands separators in currency and percent amounts.
        ("en", "$12,500", "twelve thousand five hundred dollars"),
        ("en", "$1,234.56", "one thousand two hundred thirty four dollars fifty six cents"),
        ("en", "£2,000,000", "two million pounds"),
        ("en", "1,500%", "one thousand five hundred percent"),
        ("de", "€1.000", "tausend euro"),
        ("de", "€12.500,50", "zwölftausendfünfhundert euro fünfzig cent"),
        ("de", "1.500 %", "eintausendfünfhundert prozent"),
        ("fr", "€12 500", "douze mille cinq cents euros"),
        ("fr", "€12 500", "douze mille cinq cents euros"),
        ("fr", "1.000 €", "mille euros"),
        # Currency with more than two fractional digits isn't cents; every
        # written digit is kept, trailing zeros included.
        ("en", "$5.999", "five point nine nine nine dollars"),
        ("en", "$5.990", "five point nine nine zero dollars"),
        ("en", "$5.000", "five point zero zero zero dollars"),
        # Decimals.
        ("en", "3.5", "three point five"),
        ("en", "3.5%", "three point five percent"),
        ("en", "3.0%", "three point zero percent"),
        ("en", "3.50%", "three point five zero percent"),
        ("de", "3,50 %", "drei komma fünf null prozent"),
        ("en", "0.5", "zero point five"),
        ("en", ".5", "point five"),
        ("en", "version 2.1", "version two point one"),
        ("de", "3,5", "drei komma fünf"),
        ("de", "3,5 %", "drei komma fünf prozent"),
        ("fr", "3,5", "trois virgule cinq"),
        ("fr", "3,5 %", "trois virgule cinq pour cent"),
    ],
)
def test_number_formats_converge_with_spoken_form(language, written, spoken):
    assert normalize_for_wer(written, language) == normalize_for_wer(spoken, language), (
        f"\n  {written!r} → {normalize_for_wer(written, language)!r}"
        f"\n  {spoken!r} → {normalize_for_wer(spoken, language)!r}"
    )


@pytest.mark.parametrize(
    "language, a, b",
    [
        ("en", "35", "3.5"),
        ("en", "35%", "3.5%"),
        ("en", "thirty five", "three point five"),
        ("de", "35 %", "3,5 %"),
        ("fr", "35 %", "3,5 %"),
    ],
)
def test_decimal_separator_is_not_dropped(language, a, b):
    assert normalize_for_wer(a, language) != normalize_for_wer(b, language)


@pytest.mark.parametrize(
    "language, text, expected",
    [
        ("en", "192.168.0.1", "1 9 2 1 6 8 0 1"),
        ("en", "1.2.3", "1 2 3"),
        ("en", "1,2,3", "1 2 3"),
        ("de", "1.1.2024", "1 1 2 0 2 4"),
    ],
)
def test_separator_chains_are_not_numbers(language, text, expected):
    assert normalize_for_wer(text, language) == expected


@pytest.mark.parametrize(
    "language, text, expected",
    [
        ("en", "12,500 and 1,234,567", "12500 and 1234567"),
        ("en", "12,50", "12,50"),
        ("en", "1,2345", "1,2345"),
        ("de", "12.500", "12500"),
        ("fr", "12 500 et 12 500", "12500 et 12500"),
    ],
)
def test_remove_thousands_separators(language, text, expected):
    assert RemoveThousandsSeparators(language).process_string(text) == expected


@pytest.mark.parametrize(
    "language, text, expected",
    [
        ("en", "3.5 and 3,5", "3 point 5 and 3 point 5"),
        ("en", "at .5", "at point 5"),
        ("en", "1.2.3", "1.2.3"),
        ("de", "3,5", "3 komma 5"),
        ("fr", "3,5", "3 virgule 5"),
    ],
)
def test_normalize_decimals(language, text, expected):
    assert NormalizeDecimals(language).process_string(text) == expected


@pytest.mark.parametrize(
    "language, text",
    [
        ("en", "it was $12,500.50, about 3.5% or .5 of 1,000"),
        ("de", "es kostet €12.500,50, etwa 3,5 %"),
        ("fr", "ça coûte €12 500,50, environ 3,5 %"),
    ],
)
def test_number_formats_idempotent(language, text):
    once = normalize_for_wer(text, language)
    assert normalize_for_wer(once, language) == once


# ===========================================================================
# ORDINAL NORMALIZATION
# ===========================================================================


@pytest.mark.parametrize(
    "input_text, expected_fragment",
    [
        ("1st place", "first place"),
        ("2nd attempt", "second attempt"),
        ("3rd floor", "third floor"),
        ("15th anniversary", "fifteenth anniversary"),
    ],
)
def test_ordinal_normalization(input_text, expected_fragment):
    t = NormalizeOrdinals()
    result = t.process_string(input_text)
    assert expected_fragment in result, f"{input_text!r} → {result!r}"


def test_ordinal_zero_wer():
    ref = "first place"
    hyp = "1st place"
    assert wer(ref, hyp) == 0.0, f"WER={wer(ref, hyp)}"


# ===========================================================================
# SYMBOL NORMALIZATION
# ===========================================================================


@pytest.mark.parametrize(
    "input_text, expected_fragment",
    [
        ("cats & dogs", "cats and dogs"),
        ("rock & roll", "rock and roll"),
    ],
)
def test_symbol_normalization(input_text, expected_fragment):
    t = NormalizeSymbols()
    result = t.process_string(input_text)
    assert expected_fragment in result, f"{input_text!r} → {result!r}"


def test_symbol_zero_wer():
    ref = "cats and dogs"
    hyp = "cats & dogs"
    assert wer(ref, hyp) == 0.0, f"WER={wer(ref, hyp)}"


# ===========================================================================
# HYPHENATED COMPOUNDS
# ===========================================================================


@pytest.mark.parametrize(
    "input_text, expected",
    [
        ("fixed-term", "fixed term"),
        ("great-grandparents", "great grandparents"),
        ("merry-go-round", "merry go round"),
        ("state-of-the-art", "state of the art"),
        ("3-kilogram", "3 kilogram"),
        ("FL-9902", "FL 9902"),
        # Only intra-word hyphens split; boundary hyphens pass through
        # (RemovePunctuation drops them downstream).
        ("-dangling", "-dangling"),
        ("trailing-", "trailing-"),
        ("well - known", "well - known"),
    ],
)
def test_split_hyphenated_words(input_text, expected):
    t = SplitHyphenatedWords()
    assert t.process_string(input_text) == expected


@pytest.mark.parametrize(
    "input_text, expected",
    [
        ("your fixed-term deposit", "your fixed term deposit"),
        ("great-grandparents", "great grandparents"),
        ("a 3-kilogram weight", "a 3 kilogram weight"),
        ("a 4-hour shift", "a 4 hour shift"),
        ("well-known, state-of-the-art!", "well known state of the art"),
        # Boundary hyphens are dropped without joining the neighbors.
        ("-dangling and trailing-", "dangling and trailing"),
        # Alphanumeric IDs split symmetrically around the digit run.
        ("FL-9902 and IC-6620", "fl 9 9 0 2 and ic 6 6 2 0"),
        # Phone and date formats were already symmetric: digit runs expand
        # identically whether the hyphen is split or deleted.
        ("call 555-123-4567", "call 5 5 5 1 2 3 4 5 6 7"),
        ("on 2026-09-28", "on 2 0 2 6 0 9 2 8"),
        # Hyphenated number words still reach text2num with hyphens intact.
        ("twenty-one", "2 1"),
    ],
)
def test_hyphenated_compounds_normalize(input_text, expected):
    assert normalize_for_wer(input_text) == expected


@pytest.mark.parametrize(
    "ref, hyp",
    [
        # Hyphenated vs spaced spellings of the same words must score zero in
        # both directions (ML-1725).
        ("your fixed-term deposit", "your fixed term deposit"),
        ("your fixed term deposit", "your fixed-term deposit"),
        ("state-of-the-art", "state of the art"),
        ("a 3-kilogram weight", "a 3 kilogram weight"),
        ("FL-9902", "fl 9902"),
    ],
)
def test_hyphenated_compounds_zero_wer(ref, hyp):
    score = wer(ref, hyp)
    assert score == 0.0, (
        f"\nWER={score:.4f} (expected 0.0)"
        f"\n  ref: {ref!r} → {normalize_for_wer(ref)!r}"
        f"\n  hyp: {hyp!r} → {normalize_for_wer(hyp)!r}"
    )


@pytest.mark.parametrize(
    "ref, hyp, description",
    [
        ("great-grandparents", "great grandmothers", "one part of compound wrong"),
        ("mother-in-law", "stepfather", "whole compound wrong"),
        ("fixed-term", "variable rate", "different words entirely"),
    ],
)
def test_hyphenated_compound_errors_have_nonzero_wer(ref, hyp, description):
    score = wer(ref, hyp)
    assert score > 0.0, f"[{description}] Expected WER > 0 but got {score}"


@pytest.mark.parametrize(
    "ref, hyp, language",
    [
        ("arc-en-ciel", "arc en ciel", "fr"),
        ("E-Mail-Adresse", "e mail adresse", "de"),
    ],
)
def test_hyphenated_compounds_zero_wer_other_languages(ref, hyp, language):
    score = jiwer.wer(
        normalize_for_wer(ref, language=language),
        normalize_for_wer(hyp, language=language),
    )
    assert score == 0.0, f"[{language}] WER={score:.4f} (expected 0.0)"


def test_hyphenated_compounds_idempotent():
    once = normalize_for_wer("your fixed-term deposit, state-of-the-art!")
    assert normalize_for_wer(once) == once


def test_hyphen_split_applies_to_language_agnostic_fallback():
    assert normalize_for_wer("fixed-term", language="es") == "fixed term"


# ===========================================================================
# COMPOUND SPELLINGS (closed / hyphenated / open)
# ===========================================================================


@pytest.mark.parametrize("open_form, closed", sorted(EN_OPEN_COMPOUNDS.items()))
def test_open_compound_spellings_zero_wer(open_form, closed):
    hyphenated = open_form.replace(" ", "-")
    for hyp in (closed, hyphenated):
        assert wer(f"the {open_form} again", f"the {hyp} again") == 0.0, hyp


@pytest.mark.parametrize("hyphenated", sorted(EN_HYPHENATED_COMPOUNDS))
def test_hyphenated_compound_matches_closed_form(hyphenated):
    closed = hyphenated.replace("-", "")
    assert wer(f"the {hyphenated} again", f"the {closed} again") == 0.0


@pytest.mark.parametrize("hyphenated", sorted(EN_HYPHENATED_COMPOUNDS))
def test_hyphenated_compound_open_form_stays_apart(hyphenated):
    # "set up the call" is the verb, not the noun "setup".
    open_form = hyphenated.replace("-", " ")
    assert normalize_for_wer(open_form) == open_form


@pytest.mark.parametrize(
    "ref, hyp",
    [
        ("Send me an e-mail.", "Send me an email."),
        ("Ask your co-worker.", "Ask your coworker."),
        ("A non-profit group", "a nonprofit group"),
        ("Install the anti-virus", "install the antivirus"),
        ("a multi-player game", "a multiplayer game"),
        ("micro-manage", "micromanage"),
        ("a pre-existing condition", "a preexisting condition"),
        ("two start-ups", "two startups"),
        ("the back seats", "the backseats"),
        ("She was short-listed.", "She was shortlisted."),
        ("He is short listed.", "He is shortlisted."),
        ("I was e-mailing them", "I was emailing them"),
        ("50 per cent", "50%"),
        ("Connect to the Wi-Fi", "connect to the wifi"),
    ],
)
def test_compound_spellings_zero_wer(ref, hyp):
    assert wer(ref, hyp) == 0.0


@pytest.mark.parametrize(
    "text, expected",
    [
        # Spelled letters and codes keep their hyphen split.
        ("E-L-L-A", "e l l a"),
        ("E-4", "e 4"),
        ("co-ab12", "co ab 1 2"),
        # "re-" marks a different word ("re-sign" vs "resign").
        ("re-sign the form", "re sign the form"),
        # Hyphen-dominant nouns keep matching their open spelling.
        ("a follow-up call", "a follow up call"),
        ("check-in", "check in"),
        # Open forms with another reading are left alone.
        ("on line 3", "on line 3"),
        ("every day", "every day"),
        ("set it up", "set it up"),
        # Only whole words join.
        ("the feedback seat", "the feedback seat"),
    ],
)
def test_compound_spellings_leave_other_text_alone(text, expected):
    assert normalize_for_wer(text) == expected


@pytest.mark.parametrize(
    "ref, hyp",
    [
        ("every day", "everyday"),
        ("set up the call", "setup the call"),
        ("any more", "anymore"),
        ("the dead line", "the deadline"),
    ],
)
def test_compounds_with_different_meaning_nonzero_wer(ref, hyp):
    assert wer(ref, hyp) > 0.0


def test_join_hyphenated_compounds_transform():
    t = JoinHyphenatedCompounds()
    assert t.process_string("E-mail the Set-Up, fixed-term") == "Email the SetUp, fixed-term"


def test_join_open_compounds_transform():
    t = JoinOpenCompounds()
    assert t.process_string("back seat short listed web sites") == ("backseat shortlisted websites")


def test_compound_tables_are_consistent():
    for open_form, closed in EN_OPEN_COMPOUNDS.items():
        assert closed == open_form.replace(" ", ""), open_form
        assert closed not in EN_SPELLING_VARIANTS, closed
    for hyphenated in EN_HYPHENATED_COMPOUNDS:
        assert hyphenated.count("-") == 1, hyphenated
        assert hyphenated.replace("-", " ") not in EN_OPEN_COMPOUNDS, hyphenated
        assert hyphenated.replace("-", "") not in EN_SPELLING_VARIANTS, hyphenated


def test_compound_spellings_idempotent():
    once = normalize_for_wer("the back-seat e-mail set-up, short listed")
    assert normalize_for_wer(once) == once


@pytest.mark.parametrize("language", ["de", "fr", "es"])
def test_compound_spellings_english_only(language):
    assert normalize_for_wer("back seat e-mail", language=language) == "back seat e mail"


# ===========================================================================
# TYPOGRAPHIC APOSTROPHES
# ===========================================================================


@pytest.mark.parametrize(
    "input_text, expected",
    [
        ("he’s", "he's"),
        ("don‘t", "don't"),
        ("heʼs", "he's"),
        # Quote marks at word edges are not apostrophes.
        ("‘sorry’", "‘sorry’"),
        ("the students’ books", "the students’ books"),
        ("", ""),
    ],
)
def test_normalize_apostrophes(input_text, expected):
    assert NormalizeApostrophes().process_string(input_text) == expected


@pytest.mark.parametrize(
    "input_text, expected",
    [
        ("He’s married.", "he is married"),
        ("Men don’t live", "men do not live"),
        ("I’m sure it’ll work", "i am sure it will work"),
        ("‘sorry’ she said", "sorry she said"),
    ],
)
def test_typographic_apostrophes_full_pipeline(input_text, expected):
    assert normalize_for_wer(input_text) == expected


@pytest.mark.parametrize(
    "input_text, expected",
    [
        ("Won't go", "will not go"),
        ("Won’t go", "will not go"),
        ("Can't go", "can not go"),
        ("Let's go", "let us go"),
        ("DON'T GO", "do not go"),
        ("I’M HERE", "i am here"),
    ],
)
def test_capitalized_contractions_expand(input_text, expected):
    assert normalize_for_wer(input_text) == expected


def test_typographic_and_ascii_apostrophes_zero_wer():
    assert wer("He’s married, men don’t live", "He's married, men don't live") == 0.0


# ===========================================================================
# SPELLING VARIANTS (US/UK)
# ===========================================================================


@pytest.mark.parametrize(
    "input_text, expected",
    [
        ("travelling", "traveling"),
        ("colour", "color"),
        ("centre", "center"),
        ("organised behaviour", "organized behavior"),
        # Already-American spellings pass through unchanged.
        ("traveling", "traveling"),
        ("color", "color"),
        # Adverb is spelt the same in US English; upstream's mapping to the
        # noun "tranquility" is one of our documented deviations.
        ("tranquilly", "tranquilly"),
        # Exact whole-token match only: "coloury" contains "colour" but is not
        # a table key, so a substring replace would corrupt it to "colory".
        ("coloury", "coloury"),
        ("travel", "travel"),
        ("", ""),
    ],
)
def test_normalize_spelling_variants(input_text, expected):
    t = NormalizeSpellingVariants()
    assert t.process_string(input_text) == expected


@pytest.mark.parametrize(
    "input_text, expected",
    [
        ("Travelling", "traveling"),
        # Punctuation is removed before the lookup, so attached punctuation
        # does not shield a variant from matching.
        ("travelling, travelling.", "traveling traveling"),
        ("the Colour of the Centre", "the color of the center"),
    ],
)
def test_spelling_variants_normalize_full_pipeline(input_text, expected):
    assert normalize_for_wer(input_text) == expected


@pytest.mark.parametrize(
    "ref, hyp",
    [
        # British vs American spellings of the same words must score zero in
        # both directions.
        ("I am travelling to London", "I am traveling to London"),
        ("I am traveling to London", "I am travelling to London"),
        ("the colour of the centre", "the color of the center"),
        ("organised behaviour", "organized behavior"),
        ("my favourite aeroplane", "my favorite airplane"),
        # Corrected upstream entries: inflection preserved, not just spelling.
        ("pummelled", "pummeled"),
        ("pummelling", "pummeling"),
        ("snowploughs", "snowplows"),
        ("a love philtre", "a love philter"),
        ("an archaeological dig", "an archeological dig"),
    ],
)
def test_spelling_variants_zero_wer(ref, hyp):
    score = wer(ref, hyp)
    assert score == 0.0, (
        f"\nWER={score:.4f} (expected 0.0)"
        f"\n  ref: {ref!r} → {normalize_for_wer(ref)!r}"
        f"\n  hyp: {hyp!r} → {normalize_for_wer(hyp)!r}"
    )


@pytest.mark.parametrize(
    "ref, hyp, description",
    [
        ("travelling", "flying", "different word entirely"),
        ("the colour", "the smell", "one word wrong"),
        ("a love philtre", "a love filter", "philtre is not filter"),
        ("five tonnes", "five tons", "metric vs. short ton"),
    ],
)
def test_spelling_variant_errors_have_nonzero_wer(ref, hyp, description):
    score = wer(ref, hyp)
    assert score > 0.0, f"[{description}] Expected WER > 0 but got {score}"


@pytest.mark.parametrize("language", ["de", "fr"])
def test_spelling_variants_noop_for_other_languages(language):
    # English spellings must not be rewritten by other languages' tables.
    assert normalize_for_wer("travelling colour", language=language) == "travelling colour"


def test_spelling_variants_not_in_language_agnostic_fallback():
    assert normalize_for_wer("travelling", language="es") == "travelling"


def test_spelling_variants_idempotent():
    once = normalize_for_wer("travelling to the centre, my favourite colour")
    assert normalize_for_wer(once) == once


def test_spelling_table_documented_deviations():
    # Locks the deliberate deviations from Whisper's english.json listed in
    # the en_spelling_variants.py header. Re-vendoring the upstream table
    # would reintroduce the morphology-changing mappings below and fail here.
    assert EN_SPELLING_VARIANTS["pummelled"] == "pummeled"
    assert EN_SPELLING_VARIANTS["pummelling"] == "pummeling"
    assert EN_SPELLING_VARIANTS["snowploughs"] == "snowplows"
    assert "tranquilly" not in EN_SPELLING_VARIANTS
    assert EN_SPELLING_VARIANTS["philtre"] == "philter"
    assert EN_SPELLING_VARIANTS["philtres"] == "philters"
    for removed in ("tonne", "tonnes", "gage", "gaged", "gages", "gaging"):
        assert removed not in EN_SPELLING_VARIANTS
    # Upstream American -> British entries, flipped to British -> American.
    for british, american in [
        ("archaeological", "archeological"),
        ("battleaxe", "battleax"),
        ("glamour", "glamor"),
        ("travelogue", "travelog"),
        ("travelogues", "travelogs"),
    ]:
        assert EN_SPELLING_VARIANTS[british] == american
        assert american not in EN_SPELLING_VARIANTS
    assert EN_SPELLING_VARIANTS["archaeology"] == "archeology"
    assert "flyer / flier" not in EN_SPELLING_VARIANTS


@pytest.mark.parametrize(
    "ref, hyp",
    [
        # Additions beyond the upstream table (ML-2059).
        ("telecentre", "telecenter"),
        ("the authorisation was granted", "the authorization was granted"),
        ("authorisations", "authorizations"),
        ("western civilisation", "western civilization"),
        ("capitalisation", "capitalization"),
    ],
)
def test_spelling_variant_additions_zero_wer(ref, hyp):
    assert wer(ref, hyp) == 0.0


def test_spelling_table_additions_do_not_override_upstream():
    assert not set(_ADDITIONS) & set(_UPSTREAM)


def test_spelling_table_canonical_side_is_american():
    # No canonical value may itself be rewritten (the table is idempotent),
    # so a reversed American -> British entry cannot hide behind a chain.
    assert not set(EN_SPELLING_VARIANTS.values()) & set(EN_SPELLING_VARIANTS)


# ===========================================================================
# NAME VARIANTS
# ===========================================================================


@pytest.mark.parametrize(
    "input_text, expected",
    [
        ("stephen", "steven"),
        ("balthasar", "balthazar"),
        ("katherine and kathryn", "catherine and catherine"),
        # Canonical spellings and non-name words pass through.
        ("steven", "steven"),
        ("mark the grey door", "mark the grey door"),
        ("", ""),
    ],
)
def test_normalize_name_variants(input_text, expected):
    assert NormalizeNameVariants().process_string(input_text) == expected


@pytest.mark.parametrize(
    "ref, hyp",
    [
        ("Balthasar arrived", "Balthazar arrived"),
        ("Stephen and Jon", "Steven and John"),
        ("Mohammed’s brother", "Muhammad's brother"),
    ],
)
def test_name_variants_zero_wer(ref, hyp):
    assert wer(ref, hyp) == 0.0


def test_name_variants_different_names_nonzero_wer():
    assert wer("Steven arrived", "Stefan arrived") > 0.0


@pytest.mark.parametrize("language", ["de", "fr", "es"])
def test_name_variants_english_only(language):
    assert normalize_for_wer("Stephen", language=language) == "stephen"


def test_name_table_is_idempotent_and_disjoint_from_spelling_table():
    assert not set(EN_NAME_VARIANTS.values()) & set(EN_NAME_VARIANTS)
    assert not set(EN_NAME_VARIANTS) & set(EN_SPELLING_VARIANTS)
    # Names run after spellings, so a canonical name that is also a spelling
    # key would be rewritten again on a second pass.
    assert not set(EN_NAME_VARIANTS.values()) & set(EN_SPELLING_VARIANTS)


@pytest.mark.parametrize(
    "text, expected",
    [("the Allen key", "the allen key"), ("Sofia, Bulgaria", "sofia bulgaria")],
)
def test_name_variants_leave_common_words_alone(text, expected):
    assert normalize_for_wer(text) == expected


# ===========================================================================
# COLLOQUIAL FORMS (German short forms, okay → ok)
# ===========================================================================


@pytest.mark.parametrize("short, full", sorted(DE_COLLOQUIAL_FORMS.items()))
def test_german_colloquial_form_matches_full_form(short, full):
    ref = f"also gut {short} danke"
    hyp = f"also gut {full} danke"
    assert wer_de(ref, hyp) == 0.0


@pytest.mark.parametrize(
    "ref, hyp",
    [
        ("Ich hab nen Termin.", "Ich habe einen Termin."),
        ("Gibt's noch was?", "Gibt es noch was?"),
        ("Gibt’s noch was?", "gibts noch was"),
        ("Wär super, wenn das ginge.", "Wäre super, wenn das ginge."),
        ("Liegt aufm Tisch.", "Liegt auf dem Tisch."),
        ("Okay, tschau!", "OK, ciao!"),
    ],
)
def test_german_colloquial_sentences_zero_wer(ref, hyp):
    assert wer_de(ref, hyp) == 0.0


@pytest.mark.parametrize(
    "text, expected",
    [
        # "ne" can mean "eine", "nein" or "nicht wahr"; "nee" means "nein".
        ("Ne, danke.", "ne danke"),
        ("Nee, das wäre alles.", "nee das wäre alles"),
        ("Das passt, oder ne?", "das passt oder ne"),
        # Present tense "ihr könnt" is not "könnte".
        ("Ihr könnt kommen.", "ihr könnt kommen"),
        # "aufn" is "auf den" or "auf einen".
        ("Leg es aufn Stapel.", "leg es aufn stapel"),
    ],
)
def test_german_ambiguous_short_forms_unchanged(text, expected):
    assert normalize_for_wer(text, language="de") == expected


@pytest.mark.parametrize(
    "ref, hyp",
    [
        ("Sag das bitte nochmal.", "Sag das bitte noch mal."),
        ("Es regnet, sodass wir bleiben.", "Es regnet, so dass wir bleiben."),
        ("Wieviel kostet das?", "Wie viel kostet das?"),
        ("Wieviele sind es?", "Wie viele sind es?"),
        ("Das geht garnicht.", "Das geht gar nicht."),
        ("Ich bin zuhause.", "Ich bin zu Hause."),
    ],
)
def test_german_joined_and_split_spellings_zero_wer(ref, hyp):
    assert wer_de(ref, hyp) == 0.0


def test_german_zurzeit_not_split():
    assert normalize_for_wer("Zurzeit nicht.", language="de") == "zurzeit nicht"


def test_german_ne_and_eine_still_differ():
    assert wer_de("Ich hätte gern eine Pizza", "Ich hätte gern ne Pizza") > 0.0


def test_okay_matches_ok():
    assert wer("Okay, sounds good", "OK, sounds good") == 0.0
    assert wer_de("Okay, passt", "OK, passt") == 0.0


def test_colloquial_forms_noop_for_french():
    assert NormalizeColloquialForms(language="fr").process_string("okay hab") == "okay hab"


def test_colloquial_table_is_idempotent():
    keys = set(DE_COLLOQUIAL_FORMS)
    assert not {word for full in DE_COLLOQUIAL_FORMS.values() for word in full.split()} & keys


# ===========================================================================
# LETTER/DIGIT BOUNDARIES
# ===========================================================================


@pytest.mark.parametrize(
    "input_text, expected",
    [
        ("user123", "user 123"),
        ("4g", "4 g"),
        ("a4b", "a 4 b"),
        ("3 point 5", "3 point 5"),
        ("", ""),
    ],
)
def test_split_letter_digit_boundaries(input_text, expected):
    assert SplitLetterDigitBoundaries().process_string(input_text) == expected


@pytest.mark.parametrize(
    "ref, hyp, language",
    [
        ("kunde345@outlook.de", "kunde 3 4 5 at outlook punkt de", "de"),
        ("my id is user123", "my id is user one two three", "en"),
        ("4G network", "four G network", "en"),
    ],
)
def test_letters_and_digits_split_zero_wer(ref, hyp, language):
    assert normalize_for_wer(ref, language=language) == normalize_for_wer(hyp, language=language)


# ===========================================================================
# IDEMPOTENCE — all new transforms applied twice = applied once
# ===========================================================================


@pytest.mark.parametrize(
    "text",
    [
        "email me at user@example.com for $5.99 or 50% off",
        "1st place Dr. Smith with 100% at https://example.com",
        "um I I think it costs $3.50",
        "visit https://my-site.org or call us",
        "I am travelling to the centre, my favourite colour",
        "He’s Stephen’s friend from the telecentre",
        "okay, user123 has a 4g plan",
    ],
)
def test_full_pipeline_idempotent(text):
    once = normalize_for_wer(text)
    twice = normalize_for_wer(once)
    assert once == twice, f"Not idempotent:\n  once:  {once!r}\n  twice: {twice!r}"


# ===========================================================================
# EDGE CASES
# ===========================================================================


def test_empty_string():
    assert normalize_for_wer("") == ""


def test_whitespace_only():
    assert normalize_for_wer("   ") == ""


def test_single_digit_unchanged():
    from extended_wer_normalizer.transforms import ExpandDigitRuns

    t = ExpandDigitRuns()
    assert t.process_string("5") == "5"


def test_digit_run_already_separated():
    from extended_wer_normalizer.transforms import ExpandDigitRuns

    t = ExpandDigitRuns()
    assert t.process_string("0 1 7 6") == "0 1 7 6"


def test_decimal_digits_not_split():
    from extended_wer_normalizer.transforms import ExpandDigitRuns

    t = ExpandDigitRuns()
    assert t.process_string("5.99") == "5.99"
    assert t.process_string("3.14159") == "3.14159"


def test_digit_words_mixed_case():
    assert normalize_for_wer("ZERO ONE SEVEN SIX") == normalize_for_wer("0 1 7 6")


def test_digit_word_preserves_adjacent_punctuation():
    from extended_wer_normalizer.transforms import DigitWordsToChars

    t = DigitWordsToChars()
    assert t.process_string("one.") == "1."
    assert t.process_string("two,") == "2,"


def test_digit_words_to_chars_skips_compositional_neighbors():
    """`DigitWordsToChars` in isolation leaves digit-words next to a
    compositional number word alone. The pipeline-level conversion of
    "twenty one" → "21" is handled by `CompoundSpokenNumbersToDigits`.
    """
    from extended_wer_normalizer.transforms import DigitWordsToChars

    t = DigitWordsToChars()
    assert t.process_string("twenty one") == "twenty one"
    assert t.process_string("one hundred") == "one hundred"


def test_compound_spoken_numbers_to_digits_en():
    """Direct unit tests for `CompoundSpokenNumbersToDigits` in English."""
    from extended_wer_normalizer.transforms import CompoundSpokenNumbersToDigits

    t = CompoundSpokenNumbersToDigits("en")
    # Compositional spoken numbers → digit strings.
    assert t.process_string("twenty one") == "21"
    assert t.process_string("thirty five") == "35"
    assert t.process_string("one hundred twenty three") == "123"
    assert t.process_string("two hundred twenty one") == "221"
    assert t.process_string("one thousand") == "1000"
    assert t.process_string("one thousand two hundred") == "1200"
    # Solo teen / tens / scale words also convert.
    assert t.process_string("twelve") == "12"
    assert t.process_string("twenty") == "20"
    # Embedded in surrounding text.
    assert t.process_string("call ext twenty one now") == "call ext 21 now"
    # Trailing punctuation preserved.
    assert t.process_string("twenty one.") == "21."
    # Isolated single-digit words: left alone (handled downstream by DigitWordsToChars).
    assert t.process_string("one") == "one"


def test_compound_spoken_numbers_to_digits_de():
    """German compound numbers: `<units>und<tens>` is a single word."""
    from extended_wer_normalizer.transforms import CompoundSpokenNumbersToDigits

    t = CompoundSpokenNumbersToDigits("de")
    assert t.process_string("einundzwanzig") == "21"
    assert t.process_string("fünfunddreißig") == "35"
    assert t.process_string("einhundertdreiundzwanzig") == "123"
    assert t.process_string("zweihunderteinundzwanzig") == "221"
    assert t.process_string("eintausend") == "1000"
    assert t.process_string("vierundneunzig") == "94"
    assert t.process_string("zwölf") == "12"


def test_compound_spoken_numbers_to_digits_fr():
    """French: hyphenated and `et`-joined forms, `quatre-vingt` multiplication."""
    from extended_wer_normalizer.transforms import CompoundSpokenNumbersToDigits

    t = CompoundSpokenNumbersToDigits("fr")
    assert t.process_string("vingt et un") == "21"
    assert t.process_string("vingt-et-un") == "21"
    assert t.process_string("trente-cinq") == "35"
    assert t.process_string("cent vingt-trois") == "123"
    assert t.process_string("deux cent vingt et un") == "221"
    assert t.process_string("mille") == "1000"
    assert t.process_string("quatre-vingt-quatorze") == "94"
    assert t.process_string("quatre-vingts") == "80"
    assert t.process_string("douze") == "12"


def test_compound_spoken_numbers_to_digits_unsupported_lang_noop():
    """Languages outside text2num's set fall back to no-op."""
    from extended_wer_normalizer.transforms import CompoundSpokenNumbersToDigits

    # Build a transform for a supported language, then flip the language code
    # to simulate an unsupported one. Avoids polluting the global LanguageData
    # registry that other tests rely on.
    t = CompoundSpokenNumbersToDigits("en")
    t._code = "xx"  # not in text2num's supported set
    t._enabled = False
    assert t.process_string("twenty one") == "twenty one"
    assert t.process_string("einundzwanzig") == "einundzwanzig"


def test_email_no_match_unchanged():
    t = NormalizeEmails()
    assert t.process_string("hello world") == "hello world"


def test_url_no_match_unchanged():
    t = NormalizeURLs()
    assert t.process_string("visit the website") == "visit the website"


def test_filler_consecutive():
    t = RemoveFillerWords()
    assert t.process_string("um uh yeah") == "yeah"


def test_collapse_four_repetitions():
    from extended_wer_normalizer.transforms import CollapseRepetitions

    t = CollapseRepetitions()
    assert t.process_string("yes yes yes yes") == "yes"


def test_collapse_mixed_case_repetitions():
    from extended_wer_normalizer.transforms import CollapseRepetitions

    t = CollapseRepetitions()
    assert t.process_string("Yes yes YES yes") == "Yes"


def test_currency_zero_major():
    t = NormalizeCurrency()
    assert "zero" in t.process_string("$0")


def test_currency_no_minor_when_zero():
    t = NormalizeCurrency()
    result = t.process_string("$5.00")
    assert "five dollars" in result
    assert "cent" not in result


def test_ordinal_large():
    t = NormalizeOrdinals()
    result = t.process_string("100th anniversary")
    assert "hundredth" in result


def test_percentage_zero():
    t = NormalizePercentages()
    assert "zero percent" in t.process_string("0%")


def test_percentage_decimal():
    t = NormalizePercentages()
    result = t.process_string("3.5%")
    assert "percent" in result


# ===========================================================================
# NON-ENGLISH PATH
# ===========================================================================


@pytest.mark.parametrize(
    "text, language, expected_fragment",
    [
        ("Bonjour monde!", "fr", "bonjour monde"),
        ("Das ist gut.", "de", "das ist gut"),
        ("HELLO WORLD", "es", "hello world"),
    ],
)
def test_non_english_lowercases_and_strips_punctuation(text, language, expected_fragment):
    assert normalize_for_wer(text, language=language) == expected_fragment


# ===========================================================================
# JIWER PIPELINE INTEGRATION
# ===========================================================================


def test_english_pipeline_usable_with_jiwer_wer():
    """english_wer_pipeline + ReduceToListOfListOfWords can be used with jiwer.wer."""
    from extended_wer_normalizer import english_wer_pipeline

    # english_wer_pipeline produces strings; append word-reduction for jiwer.wer
    complete = jiwer.Compose([english_wer_pipeline, jiwer.ReduceToListOfListOfWords()])
    score = jiwer.wer(
        "0176",
        "zero one seven six",
        reference_transform=complete,
        hypothesis_transform=complete,
    )
    assert score == 0.0


def test_transforms_composable_with_jiwer_builtins():
    """Individual transforms can be freely mixed with jiwer built-ins."""
    from extended_wer_normalizer.transforms import ExpandDigitRuns

    pipeline = jiwer.Compose(
        [
            ExpandDigitRuns(),
            jiwer.ToLowerCase(),
            jiwer.RemovePunctuation(),
            jiwer.RemoveMultipleSpaces(),
            jiwer.Strip(),
            jiwer.ReduceToListOfListOfWords(),
        ]
    )
    score = jiwer.wer(
        "0 1 7 6", "0176", reference_transform=pipeline, hypothesis_transform=pipeline
    )
    assert score == 0.0


# ===========================================================================
# LANGUAGE REGISTRY
# ===========================================================================


def test_supported_languages_registry():
    from extended_wer_normalizer import supported_languages

    assert supported_languages() == ["de", "en", "fr"]


def test_unsupported_language_for_full_pipeline_falls_back_to_minimal():
    # Spanish has no full pipeline; minimal lowercase + punctuation removal applies.
    assert normalize_for_wer("HOLA, ¿qué tal?", language="es") == "hola qué tal"


def test_get_language_data_raises_on_unknown_code():
    from extended_wer_normalizer.languages import get_language_data

    with pytest.raises(ValueError, match="Unsupported language"):
        get_language_data("xx")


# ===========================================================================
# GERMAN — full pipeline
# ===========================================================================


def wer_de(ref: str, hyp: str) -> float:
    return jiwer.wer(
        normalize_for_wer(ref, language="de"),
        normalize_for_wer(hyp, language="de"),
    )


@pytest.mark.parametrize(
    "input_text, expected_fragment",
    [
        ("Hr. Müller", "herr müller"),
        ("Fr. Schmidt", "frau schmidt"),
        ("Dr. Schulz", "doktor schulz"),
        ("z.B. das Auto", "zum beispiel das auto"),
        ("usw.", "und so weiter"),
        ("ca. fünf", "circa fünf"),
        ("d.h. niemand", "das heißt niemand"),
        ("Str. 5", "straße 5"),
    ],
)
def test_german_abbreviation_expansion(input_text, expected_fragment):
    from extended_wer_normalizer.transforms import ExpandAbbreviations

    t = ExpandAbbreviations(language="de")
    result = t.process_string(input_text)
    assert expected_fragment in result.lower(), f"{input_text!r} → {result!r}"


@pytest.mark.parametrize(
    "input_text, expected_fragment",
    [
        ("max@beispiel.de", "max at beispiel punkt de"),
        ("info@ai-coustics.de", "info at ai bindestrich coustics punkt de"),
    ],
)
def test_german_email_normalization(input_text, expected_fragment):
    from extended_wer_normalizer.transforms import NormalizeEmails

    t = NormalizeEmails(language="de")
    assert expected_fragment in t.process_string(input_text)


@pytest.mark.parametrize(
    "input_text, expected_fragment",
    [
        ("https://www.beispiel.de/x", "beispiel punkt de"),
        ("https://my-site.de", "my bindestrich site punkt de"),
    ],
)
def test_german_url_normalization(input_text, expected_fragment):
    from extended_wer_normalizer.transforms import NormalizeURLs

    t = NormalizeURLs(language="de")
    assert expected_fragment in t.process_string(input_text)


@pytest.mark.parametrize(
    "input_text, expected",
    [
        ("ähm hallo", "hallo"),
        ("äh ja bitte", "ja bitte"),
        ("hmm ich denke", "ich denke"),
        ("tja schade", "schade"),
        ("also gut", "gut"),
    ],
)
def test_german_filler_removal(input_text, expected):
    from extended_wer_normalizer.transforms import RemoveFillerWords

    t = RemoveFillerWords(language="de")
    assert t.process_string(input_text).strip() == expected


@pytest.mark.parametrize(
    "input_text, expected_fragment",
    [
        ("€5", "fünf euro"),
        ("€3", "drei euro"),
        ("$5", "fünf dollar"),
    ],
)
def test_german_currency_normalization(input_text, expected_fragment):
    from extended_wer_normalizer.transforms import NormalizeCurrency

    t = NormalizeCurrency(language="de")
    result = t.process_string(input_text)
    assert expected_fragment in result, f"{input_text!r} → {result!r}"


def test_german_currency_no_plural_inflection():
    """German currency units don't pluralize (Euro stays Euro)."""
    from extended_wer_normalizer.transforms import NormalizeCurrency

    t = NormalizeCurrency(language="de")
    assert "euros" not in t.process_string("€5")
    assert "dollars" not in t.process_string("$5")


@pytest.mark.parametrize(
    "input_text, expected_fragment",
    [
        ("50%", "fünfzig prozent"),
        ("100%", "einhundert prozent"),
        ("3,5%", "prozent"),  # comma-decimal accepted
        ("3.5%", "prozent"),  # period-decimal also accepted
    ],
)
def test_german_percentage_normalization(input_text, expected_fragment):
    from extended_wer_normalizer.transforms import NormalizePercentages

    t = NormalizePercentages(language="de")
    result = t.process_string(input_text)
    assert expected_fragment in result, f"{input_text!r} → {result!r}"


@pytest.mark.parametrize(
    "input_text, expected_fragment",
    [
        ("am 1. Januar treffen", "am erste Januar treffen"),
        ("am 31. Dezember", "am einunddreißigste Dezember"),
        ("100. Geburtstag", "hundertste Geburtstag"),
    ],
)
def test_german_ordinal_normalization(input_text, expected_fragment):
    from extended_wer_normalizer.transforms import NormalizeOrdinals

    t = NormalizeOrdinals(language="de")
    result = t.process_string(input_text)
    assert expected_fragment in result, f"{input_text!r} → {result!r}"


def test_german_ordinal_does_not_match_decimals():
    from extended_wer_normalizer.transforms import NormalizeOrdinals

    t = NormalizeOrdinals(language="de")
    # "1.5" is a decimal, not an ordinal — must stay untouched.
    assert t.process_string("Wert: 1.5 Liter") == "Wert: 1.5 Liter"


def test_german_ordinal_does_not_match_sentence_end():
    from extended_wer_normalizer.transforms import NormalizeOrdinals

    t = NormalizeOrdinals(language="de")
    # Period followed by end-of-string is not an ordinal.
    assert t.process_string("Es war 5.") == "Es war 5."


@pytest.mark.parametrize(
    "input_text, expected_fragment",
    [
        ("Katzen & Hunde", "katzen und hunde"),
        ("rock & roll", "rock und roll"),
    ],
)
def test_german_symbol_normalization(input_text, expected_fragment):
    from extended_wer_normalizer.transforms import NormalizeSymbols

    t = NormalizeSymbols(language="de")
    assert expected_fragment in t.process_string(input_text).lower()


@pytest.mark.parametrize(
    "ref, hyp",
    [
        ("Hr. Müller", "herr müller"),
        ("Es kostet €5", "es kostet fünf euro"),
        ("50% Rabatt", "fünfzig prozent rabatt"),
        ("ähm ja", "ja"),
        ("ich ich ich ich denke", "ich denke"),
        ("am 1. Januar", "am erste Januar"),
    ],
)
def test_german_zero_wer(ref, hyp):
    score = wer_de(ref, hyp)
    assert score == 0.0, (
        f"WER={score} (expected 0.0)\n"
        f"  ref: {ref!r} → {normalize_for_wer(ref, language='de')!r}\n"
        f"  hyp: {hyp!r} → {normalize_for_wer(hyp, language='de')!r}"
    )


@pytest.mark.parametrize(
    "text",
    [
        "Hr. Müller, am 1. Januar, ähm, ungefähr 50% Rabatt.",
        "Schreib an info@beispiel.de oder besuche https://beispiel.de",
        "Das kostet €5 und €3,50",
    ],
)
def test_german_pipeline_idempotent(text):
    once = normalize_for_wer(text, language="de")
    twice = normalize_for_wer(once, language="de")
    assert once == twice, f"Not idempotent:\n  once:  {once!r}\n  twice: {twice!r}"


# ===========================================================================
# FRENCH — full pipeline
# ===========================================================================


def wer_fr(ref: str, hyp: str) -> float:
    return jiwer.wer(
        normalize_for_wer(ref, language="fr"),
        normalize_for_wer(hyp, language="fr"),
    )


@pytest.mark.parametrize(
    "input_text, expected_fragment",
    [
        ("M. Dupont", "monsieur dupont"),
        ("Mme Dubois", "madame dubois"),
        ("Mlle Martin", "mademoiselle martin"),
        ("Dr. Petit", "docteur petit"),
        ("Pr. Lefèvre", "professeur lefèvre"),
        ("etc.", "et cetera"),
        ("env. cinq", "environ cinq"),
        ("av. de la République", "avenue de la république"),
    ],
)
def test_french_abbreviation_expansion(input_text, expected_fragment):
    from extended_wer_normalizer.transforms import ExpandAbbreviations

    t = ExpandAbbreviations(language="fr")
    result = t.process_string(input_text)
    assert expected_fragment in result.lower(), f"{input_text!r} → {result!r}"


@pytest.mark.parametrize(
    "input_text, expected_fragment",
    [
        ("max@exemple.fr", "max arobase exemple point fr"),
        ("info@mon-site.fr", "info arobase mon tiret site point fr"),
    ],
)
def test_french_email_normalization(input_text, expected_fragment):
    from extended_wer_normalizer.transforms import NormalizeEmails

    t = NormalizeEmails(language="fr")
    assert expected_fragment in t.process_string(input_text)


@pytest.mark.parametrize(
    "input_text, expected_fragment",
    [
        ("https://exemple.fr", "exemple point fr"),
        ("https://exemple-site.fr/page", "exemple tiret site point fr"),
    ],
)
def test_french_url_normalization(input_text, expected_fragment):
    from extended_wer_normalizer.transforms import NormalizeURLs

    t = NormalizeURLs(language="fr")
    assert expected_fragment in t.process_string(input_text)


@pytest.mark.parametrize(
    "input_text, expected",
    [
        ("euh bonjour", "bonjour"),
        ("ben oui", "oui"),
        ("hum d'accord", "d'accord"),
        ("alors voilà", "voilà"),
    ],
)
def test_french_filler_removal(input_text, expected):
    from extended_wer_normalizer.transforms import RemoveFillerWords

    t = RemoveFillerWords(language="fr")
    assert t.process_string(input_text).strip() == expected


@pytest.mark.parametrize(
    "input_text, expected_fragment",
    [
        ("€5", "cinq euros"),
        ("€1", "un euro"),
        ("€3.50", "cinquante centimes"),  # period also accepted
        ("€3,50", "cinquante centimes"),  # French comma-decimal
        ("$5", "cinq dollars"),
    ],
)
def test_french_currency_normalization(input_text, expected_fragment):
    from extended_wer_normalizer.transforms import NormalizeCurrency

    t = NormalizeCurrency(language="fr")
    result = t.process_string(input_text)
    assert expected_fragment in result, f"{input_text!r} → {result!r}"


@pytest.mark.parametrize(
    "input_text, expected_fragment",
    [
        ("50%", "cinquante pour cent"),
        ("100%", "cent pour cent"),
        ("3,5%", "pour cent"),
        ("3.5%", "pour cent"),
    ],
)
def test_french_percentage_normalization(input_text, expected_fragment):
    from extended_wer_normalizer.transforms import NormalizePercentages

    t = NormalizePercentages(language="fr")
    result = t.process_string(input_text)
    assert expected_fragment in result, f"{input_text!r} → {result!r}"


@pytest.mark.parametrize(
    "input_text, expected_fragment",
    [
        ("1er janvier", "premier janvier"),
        ("2e étage", "deuxième étage"),
        ("15e siècle", "quinzième siècle"),
        ("100e fois", "centième fois"),
    ],
)
def test_french_ordinal_normalization(input_text, expected_fragment):
    from extended_wer_normalizer.transforms import NormalizeOrdinals

    t = NormalizeOrdinals(language="fr")
    result = t.process_string(input_text)
    assert expected_fragment in result, f"{input_text!r} → {result!r}"


@pytest.mark.parametrize(
    "input_text, expected_fragment",
    [
        ("chats & chiens", "chats et chiens"),
        ("noir & blanc", "noir et blanc"),
    ],
)
def test_french_symbol_normalization(input_text, expected_fragment):
    from extended_wer_normalizer.transforms import NormalizeSymbols

    t = NormalizeSymbols(language="fr")
    assert expected_fragment in t.process_string(input_text).lower()


@pytest.mark.parametrize(
    "input_text, expected",
    [
        ("j'aime", "j aime"),
        ("l'eau", "l eau"),
        ("d'accord", "d accord"),
        ("qu'il pense", "qu il pense"),
        ("jusqu'ici", "jusqu ici"),
        # Typographic apostrophe also handled
        ("c’est ça", "c est ça"),
    ],
)
def test_french_elision_expansion(input_text, expected):
    from extended_wer_normalizer.transforms import ExpandFrenchElisions

    t = ExpandFrenchElisions()
    assert t.process_string(input_text) == expected


@pytest.mark.parametrize(
    "ref, hyp",
    [
        ("M. Dupont", "monsieur dupont"),
        ("Il coûte €5", "il coûte cinq euros"),
        ("50% de réduction", "cinquante pour cent de réduction"),
        ("euh oui", "oui"),
        ("oui oui oui oui", "oui"),
        ("le 1er janvier", "le premier janvier"),
        # Elision drops the apostrophe → matches written form expanded with space
        ("j'aime ça", "j aime ça"),
    ],
)
def test_french_zero_wer(ref, hyp):
    score = wer_fr(ref, hyp)
    assert score == 0.0, (
        f"WER={score} (expected 0.0)\n"
        f"  ref: {ref!r} → {normalize_for_wer(ref, language='fr')!r}\n"
        f"  hyp: {hyp!r} → {normalize_for_wer(hyp, language='fr')!r}"
    )


@pytest.mark.parametrize(
    "text",
    [
        "M. Dupont, le 1er janvier, euh, environ 50% de réduction.",
        "Écrivez à info@exemple.fr ou visitez https://exemple.fr",
        "C'est €5,99 pour deux",
    ],
)
def test_french_pipeline_idempotent(text):
    once = normalize_for_wer(text, language="fr")
    twice = normalize_for_wer(once, language="fr")
    assert once == twice, f"Not idempotent:\n  once:  {once!r}\n  twice: {twice!r}"


# ===========================================================================
# CROSS-LANGUAGE — full pipelines all idempotent on the same input shape
# ===========================================================================


@pytest.mark.parametrize("language", ["en", "de", "fr"])
def test_full_pipeline_idempotent_per_language(language):
    samples = {
        "en": "Dr. Smith's 1st visit cost $5.99 — um, around 50% off.",
        "de": "Hr. Müller, am 1. Januar, ähm, ungefähr 50% Rabatt.",
        "fr": "M. Dupont, le 1er janvier, euh, environ 50% de réduction.",
    }
    text = samples[language]
    once = normalize_for_wer(text, language=language)
    twice = normalize_for_wer(once, language=language)
    assert once == twice, f"[{language}] not idempotent:\n  once:  {once!r}\n  twice: {twice!r}"


@pytest.mark.parametrize("language", ["en", "de", "fr"])
def test_pipeline_attached_to_module_export(language):
    """The module-level pipelines are exposed and runnable."""
    from extended_wer_normalizer import (
        english_wer_pipeline,
        french_wer_pipeline,
        german_wer_pipeline,
    )

    pipelines = {
        "en": english_wer_pipeline,
        "de": german_wer_pipeline,
        "fr": french_wer_pipeline,
    }
    out = pipelines[language](["Hello world"])
    assert isinstance(out, list) and len(out) == 1
