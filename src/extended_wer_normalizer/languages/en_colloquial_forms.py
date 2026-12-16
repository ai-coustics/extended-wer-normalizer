"""Spoken English short forms mapped to their full written form.

Human transcribers mostly write "want to" and "going to"; STTs and LLM
transcribers often write "wanna" and "gonna". The words spoken are the same,
so without this map each one scores a substitution plus a deletion.

Inclusion rule. A short form is listed only if it has one dominant full form
and another WER normalizer already maps it: Whisper's English normalizer
expands "wanna", "gonna" and "gotta"; Gladia's also expands "lemme", "gimme"
and "dunno".

- "kinda" and "sorta" are left out: neither normalizer maps them.
- "wanna" can also be "want a" ("wanna drink?") and "gotta" "got a"; both
  are rare, and Whisper and Gladia read them as "want to" and "got to" too.

"dunno" maps to "do not know" because "don't know" has already been expanded
when this table is applied. No value is itself a key.
"""

EN_COLLOQUIAL_FORMS: dict[str, str] = {
    "dunno": "do not know",
    "gimme": "give me",
    "gonna": "going to",
    "gotta": "got to",
    "lemme": "let me",
    "wanna": "want to",
    # Informal spellings.
    "okay": "ok",
}
