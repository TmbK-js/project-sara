"""Text normalisation shared by loader, trie and brute force.

'Mérida', ' MERIDA ', 'merida' all normalise to 'merida' so users can type
without accents.  ñ is folded to n (users on English keyboards).
"""

_FOLD = str.maketrans({
    "á": "a", "à": "a", "ä": "a", "â": "a", "ã": "a",
    "é": "e", "è": "e", "ë": "e", "ê": "e",
    "í": "i", "ì": "i", "ï": "i", "î": "i",
    "ó": "o", "ò": "o", "ö": "o", "ô": "o", "õ": "o",
    "ú": "u", "ù": "u", "ü": "u", "û": "u",
    "ñ": "n", "ç": "c",
})


def normalize(text):
    if text is None:
        return ""
    text = text.lower().translate(_FOLD)
    return " ".join(text.split())          # trim + collapse internal whitespace


def edit_distance(a, b, limit=None):
    """Levenshtein distance with two rolling rows. Optional early exit at `limit`."""
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        cur = [i] + [0] * len(b)
        ca = a[i - 1]
        row_min = i
        for j in range(1, len(b) + 1):
            cost = 0 if ca == b[j - 1] else 1
            v = prev[j] + 1
            if cur[j - 1] + 1 < v:
                v = cur[j - 1] + 1
            if prev[j - 1] + cost < v:
                v = prev[j - 1] + cost
            cur[j] = v
            if v < row_min:
                row_min = v
        if limit is not None and row_min > limit:
            return limit + 1
        prev = cur
    return prev[len(b)]
