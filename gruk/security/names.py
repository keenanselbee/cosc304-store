"""Shared public username normalization and best-effort moderation."""
import re
import unicodedata

# Local best-effort moderation: explicit variants and compounds, never fuzzy matching.
_BLOCKED_WORDS = {
    "fuck", "fucker", "fucking", "motherfucker", "shit", "bitch", "cunt",
    "asshole", "bastard", "dick", "cock", "pussy", "whore", "slut",
    "nigger", "nigga", "faggot", "fag", "kike", "spic", "chink", "tranny",
    "retard", "retarded", "nazi", "hitler",
    "fuk", "fukk", "fuq", "phuck", "phuk", "fack", "feck",
    "fuker", "fuking", "fuqer", "fuqing", "phucker", "phucking",
    "facker", "facking", "fecker", "fecking",
    "shyt", "shite", "bitches", "bitching", "biatch", "biyatch", "bytch",
    "arsehole", "azzhole", "douchebag", "dipshit", "bullshit", "wanker",
}
_EMBEDDED_BLOCKS = {"fuck", "asshole", "nigger", "nigga", "faggot", "hitler"}
# Short stems stay out of unrestricted substring checks (Hancock, Cassidy, Fukuda).
# Their recognizable insult compounds can still be caught inside a longer handle.
_COMPOUND_ROOTS = {
    "fuck", "fuk", "fukk", "fuq", "phuck", "phuk", "fack", "feck",
    "shit", "shyt", "shite", "dick", "cock", "bitch", "biatch", "bytch",
    "ass", "arse", "azz", "cunt",
}
_COMPOUND_ENDINGS = {"face", "head", "hole", "bag", "wad", "wit", "hat", "wipe", "brain", "breath", "lord"}


def _stretched_pattern(word):
    # Allow added repeated letters, but never erase required ones: "ass" != "as".
    return ''.join(re.escape(run.group()) + '+' for run in re.finditer(r'(.)\1*', word))


def _alternatives(words):
    return '(?:' + '|'.join(_stretched_pattern(word) for word in sorted(words)) + ')'


_WORD_PATTERN = re.compile(_alternatives(_BLOCKED_WORDS) + r'(?:s+)?')
_EMBEDDED_PATTERN = re.compile(_alternatives(_EMBEDDED_BLOCKS) + '|' +
                               _alternatives(_COMPOUND_ROOTS) + _alternatives(_COMPOUND_ENDINGS))
_LOOKALIKES = str.maketrans({
    "0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t",
    "@": "a", "$": "s", "!": "i", "|": "i",
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "х": "x",
    "у": "y", "і": "i", "ј": "j", "ӏ": "l",
})


def prohibited_name(name):
    normalized = unicodedata.normalize("NFKD", name).casefold()
    normalized = "".join(c for c in normalized if unicodedata.category(c) not in ("Mn", "Cf"))
    # Check ordinary numeric handle decorations as well as leetspeak substitutions.
    for candidate in {normalized, re.sub(r'^\d+|\d+$', '', normalized.strip())}:
        tokens = re.findall(r"[a-z]+", candidate.translate(_LOOKALIKES))
        compact = "".join(tokens)
        if any(_WORD_PATTERN.fullmatch(word) for word in tokens + [compact]):
            return True
        if _EMBEDDED_PATTERN.search(compact):
            return True
    return False


def validate_name(raw):
    """Return (normalized name, field error, prohibited). Do not echo rejected names."""
    if not isinstance(raw, str) or len(raw) > 128:
        return None, "Use a name between 2 and 24 characters.", False
    name = " ".join(unicodedata.normalize("NFKC", raw).split())
    if prohibited_name(name):
        return None, None, True
    if not 2 <= len(name) <= 24:
        return None, "Use a name between 2 and 24 characters.", False
    if not all(c.isalpha() or c.isdecimal() or c in " '-" for c in name):
        return None, "Use letters, numbers, spaces, apostrophes or hyphens.", False
    if not any(c.isalpha() for c in name):
        return None, "Include at least one letter in your name.", False
    return name, None, False


