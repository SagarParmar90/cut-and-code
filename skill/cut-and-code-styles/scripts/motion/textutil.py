"""Word matching that works in every script (Latin, Devanagari, Gujarati, ...)."""
import unicodedata


def norm(w):
    """Lowercase and keep letters, digits, combining vowel signs and apostrophes.

    `[^a-z0-9']` would turn every Hindi or Gujarati word into the same empty string,
    which made the rough cut treat the whole take as one repeated phrase.
    """
    return "".join(ch for ch in w.lower().replace("\u2019", "'") if ch == "'" or unicodedata.category(ch)[0] in "LNM")
