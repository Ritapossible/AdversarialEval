"""Name folding and spelling similarity shared by the Miners that compare names.

fold() turns any spelling of a name into lowercase ASCII words: accents removed, Cyrillic
transliterated, apostrophes joined and other punctuation dropped. jaro_winkler() scores two words
from 0 to 1, favouring a shared beginning, which suits names and company words.
"""
from __future__ import annotations

import re
import unicodedata

CYRILLIC = {"а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e", "ж": "zh", "з": "z",
            "и": "i", "й": "y", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r",
            "с": "s", "т": "t", "у": "u", "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh",
            "щ": "shch", "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya", "і": "i", "ї": "yi",
            "є": "ye", "ґ": "g", "ў": "u"}
CYR_TABLE = str.maketrans(CYRILLIC)


def fold(text: str) -> str:
    """Lowercase ASCII words: accents removed, Cyrillic transliterated, punctuation dropped."""
    t = (text or "").lower().translate(CYR_TABLE)
    t = unicodedata.normalize("NFKD", t)
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"['’`´ʼ]", "", t)          # O'Brien -> obrien
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return t.strip()


def jaro_winkler(a: str, b: str) -> float:
    if a == b:
        return 1.0
    la, lb = len(a), len(b)
    if not la or not lb:
        return 0.0
    window = max(la, lb) // 2 - 1
    am, bm = [False] * la, [False] * lb
    m = 0
    for i, c in enumerate(a):
        for j in range(max(0, i - window), min(lb, i + window + 1)):
            if not bm[j] and b[j] == c:
                am[i] = bm[j] = True
                m += 1
                break
    if not m:
        return 0.0
    t, k = 0, 0
    for i in range(la):
        if am[i]:
            while not bm[k]:
                k += 1
            if a[i] != b[k]:
                t += 1
            k += 1
    jaro = (m / la + m / lb + (m - t / 2) / m) / 3
    prefix = 0
    for x, y in zip(a[:4], b[:4]):
        if x != y:
            break
        prefix += 1
    return jaro + prefix * 0.1 * (1 - jaro)
