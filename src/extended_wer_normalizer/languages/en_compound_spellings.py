"""English compounds written closed, hyphenated or open, mapped to the closed form.

The same compound appears as "backseat", "back-seat" and "back seat". The
audio is the same, so transcripts differ only in style, yet each pair scores
a substitution plus an insertion. Whisper's normalizer handles none of these;
Gladia's closes about ten hyphenated compounds and the hyphens after a few
prefixes. The closed form is canonical because it is the dominant spelling
for nearly every entry, and it makes a real miss of the word count as one
error, not two.

Usage shares below are from Google Books Ngram (English, 2010-2022, case
insensitive), as closed / open / hyphenated.

Three tables, applied in this order:

``EN_HYPHEN_JOINED_PREFIXES``: the hyphen after these prefixes is dropped
("e-mail" → "email", "co-worker" → "coworker", "non-profit" → "nonprofit").
Closed and hyphenated spellings are both common for these words (coworker
54/0/45, nonprofit 70/1/30, preexisting 42/0/58) and the open spelling is
almost never written, so joining loses no match. The part after the hyphen
must be at least two letters, so spelled letters ("E-L-L-A") and codes
("E-4", "co-ab12") stay split. "re-" is left out because the hyphen marks a
different word: "re-sign"/"resign", "re-cover"/"recover", "re-form"/"reform".

``EN_HYPHENATED_COMPOUNDS``: compounds whose hyphen is dropped but whose
open form stays apart, because the open form is a different phrase. Most are
nouns from phrasal verbs: "a set-up" is "a setup", but "set up the call" is
the verb. Listed only where the closed form outnumbers the hyphenated one
(setup 20/74/6, login 63/34/3, startup 38/15/46 is the closest call).
Hyphen-dominant nouns are left out, since closing them would split them from
their usual open spelling: follow-up (1/16/83), check-in (2/68/30), drop-off
(2/65/33), sign-up (3/91/6). "on line" ("on line 3") and "week end" stay
open for the same reason as the phrasal verbs.

``EN_OPEN_COMPOUNDS``: compounds whose open, hyphenated and closed spellings
all mean the same, mapped to the closed form. The pipeline splits hyphens
before this table applies, so each entry also covers the hyphenated
spelling. Inclusion rule:

- The open form has no other common reading. Left out: "every day" /
  "everyday", "any more", "some time", "may be", "any time", "a while", "in
  to", "on to" (different words); "dead line" (a phone line that went
  dead), "key board" (an important board), "desk top", "air line" (a hose),
  "in box" ("in box 3"), "up front" ("sit up front"), "on board", "hair
  cut" ("get my hair cut").
- Both spellings are in real use, or the open one is an older spelling
  still seen in references (web site 82/18/0, data base 97/3/0).

"short list" is kept although "a short list of items" is an ordinary
phrase: the words are the same and the stress difference is too small to
score. Joining across a sentence break ("in the back. Seat belts") cannot be
avoided once punctuation is gone; it hits reference and hypothesis alike.

Matches allow a trailing "s", and for open compounds also "ed" and "ing"
("back seats", "short-listed", "e mailing").
"""

EN_HYPHEN_JOINED_PREFIXES: tuple[str, ...] = (
    "anti",
    "co",
    "e",
    "micro",
    "multi",
    "non",
    "pre",
)

EN_HYPHENATED_COMPOUNDS: frozenset[str] = frozenset(
    {
        "back-up",
        "break-down",
        "check-out",
        "clean-up",
        "cut-off",
        "hand-out",
        "kick-off",
        "lay-out",
        "log-in",
        "log-on",
        "look-up",
        "make-up",
        "off-line",
        "on-line",
        "pay-out",
        "pick-up",
        "print-out",
        "roll-out",
        "set-up",
        "shut-down",
        "start-up",
        "take-away",
        "take-out",
        "week-end",
        "work-out",
    }
)

EN_OPEN_COMPOUNDS: dict[str, str] = {
    "back seat": "backseat",
    "ball park": "ballpark",
    "best seller": "bestseller",
    "car pool": "carpool",
    "cell phone": "cellphone",
    "chat bot": "chatbot",
    "check list": "checklist",
    "child care": "childcare",
    "data base": "database",
    "day care": "daycare",
    "day time": "daytime",
    "e mail": "email",
    "fire fighter": "firefighter",
    "good bye": "goodbye",
    "head phones": "headphones",
    "head set": "headset",
    "health care": "healthcare",
    "home page": "homepage",
    "hot line": "hotline",
    "key word": "keyword",
    "life style": "lifestyle",
    "light bulb": "lightbulb",
    "lunch time": "lunchtime",
    "night time": "nighttime",
    "pay check": "paycheck",
    "per cent": "percent",
    "play list": "playlist",
    "post code": "postcode",
    "screen shot": "screenshot",
    "short list": "shortlist",
    "smart phone": "smartphone",
    "store front": "storefront",
    "sun screen": "sunscreen",
    "time frame": "timeframe",
    "time line": "timeline",
    "touch screen": "touchscreen",
    "under way": "underway",
    "user name": "username",
    "voice mail": "voicemail",
    "web site": "website",
    "wi fi": "wifi",
    "work force": "workforce",
    "work place": "workplace",
    "zip code": "zipcode",
}
